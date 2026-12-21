"""Application settings loaded from environment variables.

Only non-sensitive operational defaults live in code. Model paths, model
thresholds, training hyperparameters, WeChat credentials and any private
species catalogue must be supplied through the local environment (``.env``
or ``config.local.*``), which is excluded from version control.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Tuple

try:  # optional at runtime; listed in requirements.txt
    from dotenv import load_dotenv

    REPO_ROOT = Path(__file__).resolve().parents[2]
    ENV_FILE = REPO_ROOT / ".env"
    if ENV_FILE.exists():
        load_dotenv(ENV_FILE, override=False)
except Exception:  # pragma: no cover - dotenv missing must not break imports
    REPO_ROOT = Path(__file__).resolve().parents[2]

API_DIR = Path(__file__).resolve().parent
DEFAULT_DB_PATH = API_DIR / "data" / "turtleeye.db"
DEFAULT_KNOWLEDGE_PATH = API_DIR / "content" / "knowledge.json"


def _raw(name: str) -> Optional[str]:
    value = os.getenv(name)
    if value is None:
        return None
    value = value.strip()
    return value or None


def _env_bool(name: str, default: bool) -> bool:
    value = _raw(name)
    if value is None:
        return default
    lowered = value.lower()
    if lowered in {"1", "true", "yes", "on"}:
        return True
    if lowered in {"0", "false", "no", "off"}:
        return False
    raise ValueError(f"{name} must be a boolean value (true/false)")


def _env_int(name: str, default: Optional[int] = None) -> Optional[int]:
    value = _raw(name)
    if value is None:
        return default
    try:
        return int(value)
    except ValueError as exc:
        raise ValueError(f"{name} must be an integer") from exc


def _env_float(name: str, default: Optional[float] = None) -> Optional[float]:
    value = _raw(name)
    if value is None:
        return default
    try:
        return float(value)
    except ValueError as exc:
        raise ValueError(f"{name} must be a number") from exc


def _env_path(name: str, default: Optional[Path] = None) -> Optional[Path]:
    value = _raw(name)
    if value is None:
        return default
    path = Path(value).expanduser()
    if not path.is_absolute():
        path = (REPO_ROOT / path).resolve()
    return path


@dataclass(frozen=True)
class Settings:
    """Runtime configuration.

    Critical parameters intentionally have no numeric defaults here. Missing
    values produce an explicit configuration error instead of falling back to
    values that were tuned for the private dataset.
    """

    demo_mode: bool = True
    database_path: Path = DEFAULT_DB_PATH
    knowledge_path: Path = DEFAULT_KNOWLEDGE_PATH
    cors_origins: Tuple[str, ...] = ()
    max_upload_mb: int = 8

    # WeChat login (server-side only; never put WX_SECRET in the mini-program)
    wx_appid: Optional[str] = None
    wx_secret: Optional[str] = None
    wx_api_base: str = "https://api.weixin.qq.com"

    # Inference configuration (private, provided locally)
    species_config_path: Optional[Path] = None
    turtle_model_path: Optional[Path] = None
    egg_model_path: Optional[Path] = None
    model_input_size: Optional[int] = None
    model_conf_threshold: Optional[float] = None
    conf_high_threshold: Optional[float] = None
    conf_medium_threshold: Optional[float] = None
    model_version: Optional[str] = None

    def __post_init__(self) -> None:
        if self.max_upload_mb < 1:
            raise ValueError("TURTLEYE_MAX_UPLOAD_MB must be >= 1")
        if self.model_input_size is not None and self.model_input_size < 32:
            raise ValueError("TURTLEYE_MODEL_INPUT_SIZE looks too small")
        for name, value in (
            ("TURTLEYE_MODEL_CONF_THRESHOLD", self.model_conf_threshold),
            ("TURTLEYE_CONF_HIGH_THRESHOLD", self.conf_high_threshold),
            ("TURTLEYE_CONF_MEDIUM_THRESHOLD", self.conf_medium_threshold),
        ):
            if value is not None and not (0.0 < value <= 1.0):
                raise ValueError(f"{name} must be in (0, 1]")
        if (
            self.conf_high_threshold is not None
            and self.conf_medium_threshold is not None
            and self.conf_high_threshold <= self.conf_medium_threshold
        ):
            raise ValueError(
                "TURTLEYE_CONF_HIGH_THRESHOLD must be greater than "
                "TURTLEYE_CONF_MEDIUM_THRESHOLD"
            )

    @property
    def wechat_configured(self) -> bool:
        return bool(self.wx_appid and self.wx_secret)

    @property
    def has_any_model(self) -> bool:
        return bool(self.turtle_model_path or self.egg_model_path)

    @property
    def inference_enabled(self) -> bool:
        return bool(
            not self.demo_mode
            and self.species_config_path
            and self.has_any_model
            and self.model_input_size
            and self.model_conf_threshold is not None
            and self.conf_high_threshold is not None
            and self.conf_medium_threshold is not None
        )

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    def missing_inference_env(self) -> Tuple[str, ...]:
        """Return names of missing environment variables for real inference."""
        missing = []
        if not self.species_config_path:
            missing.append("TURTLEYE_SPECIES_CONFIG")
        if not self.turtle_model_path and not self.egg_model_path:
            missing.append("TURTLEYE_TURTLE_MODEL_PATH/TURTLEYE_EGG_MODEL_PATH")
        if not self.model_input_size:
            missing.append("TURTLEYE_MODEL_INPUT_SIZE")
        if self.model_conf_threshold is None:
            missing.append("TURTLEYE_MODEL_CONF_THRESHOLD")
        if self.conf_high_threshold is None:
            missing.append("TURTLEYE_CONF_HIGH_THRESHOLD")
        if self.conf_medium_threshold is None:
            missing.append("TURTLEYE_CONF_MEDIUM_THRESHOLD")
        return tuple(missing)

    @classmethod
    def from_env(cls) -> "Settings":
        origins_raw = _raw("TURTLEYE_CORS_ORIGINS") or ""
        origins = tuple(o.strip() for o in origins_raw.split(",") if o.strip())
        db_path = _env_path("TURTLEYE_DB_PATH", DEFAULT_DB_PATH)
        knowledge_path = _env_path("TURTLEYE_KNOWLEDGE_PATH", DEFAULT_KNOWLEDGE_PATH)
        return cls(
            demo_mode=_env_bool("TURTLEYE_DEMO_MODE", True),
            database_path=db_path or DEFAULT_DB_PATH,
            knowledge_path=knowledge_path or DEFAULT_KNOWLEDGE_PATH,
            cors_origins=origins,
            max_upload_mb=_env_int("TURTLEYE_MAX_UPLOAD_MB", 8) or 8,
            wx_appid=_raw("WX_APPID"),
            wx_secret=_raw("WX_SECRET"),
            wx_api_base=_raw("TURTLEYE_WX_API_BASE") or "https://api.weixin.qq.com",
            species_config_path=_env_path("TURTLEYE_SPECIES_CONFIG"),
            turtle_model_path=_env_path("TURTLEYE_TURTLE_MODEL_PATH"),
            egg_model_path=_env_path("TURTLEYE_EGG_MODEL_PATH"),
            model_input_size=_env_int("TURTLEYE_MODEL_INPUT_SIZE"),
            model_conf_threshold=_env_float("TURTLEYE_MODEL_CONF_THRESHOLD"),
            conf_high_threshold=_env_float("TURTLEYE_CONF_HIGH_THRESHOLD"),
            conf_medium_threshold=_env_float("TURTLEYE_CONF_MEDIUM_THRESHOLD"),
            model_version=_raw("TURTLEYE_MODEL_VERSION"),
        )
