"""TurtleEye FastAPI application.

Run locally:
    uvicorn services.api.main:app --reload --port 8000

The app defaults to demo mode so that a fresh clone runs without any private
model weights, real observation data, images or WeChat credentials.
"""

from __future__ import annotations

import hashlib
import json
import logging
import secrets
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import Depends, FastAPI, File, Header, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from .database import Database, serialize_record
from .model_service import (
    InvalidImageError,
    ModelNotConfiguredError,
    ModelService,
    ModelServiceError,
)
from .settings import Settings
from .wechat import WeChatLoginError, exchange_code_for_openid

logger = logging.getLogger("turtleeye.api")
logging.getLogger("httpx").setLevel(logging.WARNING)

API_VERSION = "0.1.0"

IMAGE_SIGNATURES = (
    (b"\xff\xd8\xff", "JPEG"),
    (b"\x89PNG\r\n\x1a\n", "PNG"),
)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def sniff_image(data: bytes) -> Optional[str]:
    for signature, name in IMAGE_SIGNATURES:
        if data.startswith(signature):
            return name
    return None


def load_knowledge(path: Path) -> List[Dict[str, Any]]:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise RuntimeError(f"Unable to read knowledge file: {path}") from exc
    if not isinstance(raw, list):
        raise RuntimeError("Knowledge file must contain a JSON array")
    for article in raw:
        if not isinstance(article, dict):
            raise RuntimeError("Each knowledge item must be an object")
        for key in ("id", "title", "category", "emoji", "summary", "sections"):
            if key not in article:
                raise RuntimeError(f"Knowledge item is missing '{key}'")
    return raw


class LoginPayload(BaseModel):
    code: str = Field(min_length=1, max_length=256)


class FeedbackPayload(BaseModel):
    feedback: str = Field(pattern="^(correct|wrong|unsure)$")


def _client_error(status_code: int, code: str, message: str) -> HTTPException:
    return HTTPException(status_code=status_code, detail={"code": code, "message": message})


def create_app(settings: Optional[Settings] = None) -> FastAPI:
    settings = settings or Settings.from_env()
    db = Database(settings.database_path)
    db.init_db()
    knowledge = load_knowledge(settings.knowledge_path)
    model_service = ModelService(settings)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        logger.info(
            "TurtleEye API starting (demo_mode=%s, inference_enabled=%s)",
            settings.demo_mode,
            settings.inference_enabled,
        )
        yield

    app = FastAPI(
        title="TurtleEye API",
        version=API_VERSION,
        description=(
            "Identification and monitoring API for a turtle conservation "
            "mini-program. Demo mode runs without private weights or data."
        ),
        lifespan=lifespan,
    )

    if settings.cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=list(settings.cors_origins),
            allow_credentials=False,
            allow_methods=["GET", "POST"],
            allow_headers=["Authorization", "Content-Type"],
        )

    def require_user(authorization: Optional[str] = Header(default=None)) -> Dict[str, Any]:
        if not authorization or not authorization.lower().startswith("bearer "):
            raise _client_error(401, "unauthorized", "请先登录")
        token = authorization[7:].strip()
        if not token:
            raise _client_error(401, "unauthorized", "请先登录")
        user = db.get_user_by_token_hash(hash_token(token))
        if user is None:
            raise _client_error(401, "unauthorized", "登录状态已失效，请重新登录")
        return user

    # ------------------------------------------------------------------
    # Public endpoints
    # ------------------------------------------------------------------
    @app.get("/")
    def root() -> Dict[str, Any]:
        return {
            "name": "TurtleEye API",
            "version": API_VERSION,
            "docs": "/docs",
            "demo_mode": settings.demo_mode,
            "inference_enabled": settings.inference_enabled,
        }

    @app.get("/api/health")
    def health() -> Dict[str, Any]:
        return {
            "status": "ok",
            "demo_mode": settings.demo_mode,
            "inference_enabled": settings.inference_enabled,
        }

    @app.get("/api/knowledge")
    def get_knowledge() -> Dict[str, Any]:
        return {"items": knowledge}

    @app.post("/api/auth/login")
    def login(payload: LoginPayload) -> Dict[str, Any]:
        code = payload.code.strip()
        if not code:
            raise _client_error(400, "invalid_code", "登录凭证缺失")

        if settings.demo_mode:
            openid = f"demo_{hash_token(code)[:32]}"
        else:
            if not settings.wechat_configured:
                logger.error("WX_APPID / WX_SECRET are not configured")
                raise _client_error(503, "wechat_not_configured", "微信登录服务尚未配置")
            try:
                openid = exchange_code_for_openid(settings, code)
            except WeChatLoginError as exc:
                logger.warning("WeChat login failed: %s", exc)
                raise _client_error(401, "wechat_login_failed", "微信登录未通过，请重试")

        raw_token = secrets.token_urlsafe(32)
        user = db.upsert_user(openid, hash_token(raw_token))
        return {
            "token": raw_token,
            "user": {"id": user["id"], "created_at": user["created_at"]},
            "demo_mode": settings.demo_mode,
        }

    # ------------------------------------------------------------------
    # Authenticated endpoints
    # ------------------------------------------------------------------
    @app.post("/api/inference")
    async def inference(
        file: UploadFile = File(...),
        user: Dict[str, Any] = Depends(require_user),
    ) -> Dict[str, Any]:
        max_bytes = settings.max_upload_bytes
        chunks: List[bytes] = []
        total = 0
        while True:
            chunk = await file.read(1024 * 1024)
            if not chunk:
                break
            total += len(chunk)
            if total > max_bytes:
                raise _client_error(
                    413,
                    "image_too_large",
                    f"图片超过上传大小限制（{settings.max_upload_mb} MB）",
                )
            chunks.append(chunk)
        image_bytes = b"".join(chunks)
        if not image_bytes:
            raise _client_error(400, "empty_file", "未收到图片内容")
        if sniff_image(image_bytes) is None:
            raise _client_error(415, "unsupported_image_type", "仅支持 JPEG 或 PNG 图片")

        try:
            result = model_service.predict(image_bytes)
        except InvalidImageError:
            raise _client_error(400, "invalid_image", "图片内容损坏，无法解析")
        except ModelNotConfiguredError:
            logger.exception("Inference requested without complete model configuration")
            raise _client_error(
                503,
                "model_not_configured",
                "识别模型尚未配置，请联系管理员或启用演示模式",
            )
        except ModelServiceError:
            logger.exception("Inference failed")
            raise _client_error(500, "inference_failed", "识别过程出现异常，请稍后重试")

        record = db.create_record(user["id"], result)
        return serialize_record(record)

    @app.get("/api/records")
    def list_records(
        limit: int = Query(default=20, ge=1, le=100),
        offset: int = Query(default=0, ge=0),
        user: Dict[str, Any] = Depends(require_user),
    ) -> Dict[str, Any]:
        items, total = db.list_records(user["id"], limit=limit, offset=offset)
        return {
            "items": [serialize_record(item) for item in items],
            "total": total,
            "limit": limit,
            "offset": offset,
        }

    @app.get("/api/records/{record_id}")
    def get_record(
        record_id: int,
        user: Dict[str, Any] = Depends(require_user),
    ) -> Dict[str, Any]:
        record = db.get_record(user["id"], record_id)
        if record is None:
            raise _client_error(404, "not_found", "记录不存在")
        return serialize_record(record)

    @app.post("/api/records/{record_id}/feedback")
    def submit_feedback(
        record_id: int,
        payload: FeedbackPayload,
        user: Dict[str, Any] = Depends(require_user),
    ) -> Dict[str, Any]:
        updated = db.set_feedback(user["id"], record_id, payload.feedback)
        if not updated:
            raise _client_error(404, "not_found", "记录不存在")
        record = db.get_record(user["id"], record_id)
        assert record is not None
        return serialize_record(record)

    @app.get("/api/stats")
    def stats(user: Dict[str, Any] = Depends(require_user)) -> Dict[str, Any]:
        return db.get_stats(user["id"])

    return app


app = create_app()
