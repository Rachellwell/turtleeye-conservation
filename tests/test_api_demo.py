from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from scripts.generate_mock_data import write_synthetic_images
from services.api.wechat import WeChatLoginError

from conftest import auth, login


def _png_bytes(tmp_path) -> bytes:
    files = write_synthetic_images(tmp_path / "mock_png", size=24)
    return files[0].read_bytes()


def _upload(client: TestClient, token: str, data: bytes, name: str = "synthetic.png"):
    return client.post(
        "/api/inference",
        headers=auth(token),
        files={"file": (name, data, "image/png")},
    )


def test_health_and_knowledge_are_public(make_client):
    client = make_client()
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json() == {
        "status": "ok",
        "demo_mode": True,
        "inference_enabled": False,
    }

    knowledge = client.get("/api/knowledge")
    assert knowledge.status_code == 200
    items = knowledge.json()["items"]
    assert len(items) >= 8
    ids = [item["id"] for item in items]
    assert len(ids) == len(set(ids))
    for item in items:
        assert item["title"] and item["summary"] and item["sections"]


def test_login_validation_and_auth_required(make_client):
    client = make_client()
    assert client.post("/api/auth/login", json={}).status_code == 422
    blank = client.post("/api/auth/login", json={"code": "   "})
    assert blank.status_code == 400
    assert blank.json()["detail"]["code"] == "invalid_code"

    assert client.get("/api/records").status_code == 401
    bad = client.get("/api/records", headers=auth("not-a-real-token"))
    assert bad.status_code == 401
    assert bad.json()["detail"]["code"] == "unauthorized"

    ok = client.post("/api/auth/login", json={"code": "demo-code"})
    body = ok.json()
    assert body["demo_mode"] is True
    assert isinstance(body["token"], str) and len(body["token"]) >= 40
    assert body["user"]["id"] >= 1


def test_demo_inference_and_records_flow(make_client, tmp_path):
    client = make_client()
    token = login(client)
    png = _png_bytes(tmp_path)

    response = _upload(client, token, png)
    assert response.status_code == 200, response.text
    result = response.json()

    assert result["species"] == "示例物种（演示模式）"
    assert result["confidence"] == 0.0
    assert result["confidence_percent"] == 0
    assert result["confidence_level"] == "demo"
    assert result["confidence_label"] == "演示模式"
    assert result["model_version"] == "demo-no-model"
    assert result["is_mock"] is True
    assert "演示模式" in result["advice"]
    assert isinstance(result["id"], int)
    for forbidden in ("image", "image_url", "image_full_url", "latitude", "longitude", "gps"):
        assert forbidden not in result

    listing = client.get("/api/records?limit=10&offset=0", headers=auth(token))
    assert listing.status_code == 200
    payload = listing.json()
    assert payload["total"] == 1
    assert payload["limit"] == 10
    assert payload["items"][0]["id"] == result["id"]
    assert payload["items"][0]["is_mock"] is True

    detail = client.get(f"/api/records/{result['id']}", headers=auth(token))
    assert detail.status_code == 200
    assert detail.json()["feedback"] is None

    stats = client.get("/api/stats", headers=auth(token))
    assert stats.json() == {"total": 1, "correct": 0, "wrong": 0, "unsure": 0}

    feedback = client.post(
        f"/api/records/{result['id']}/feedback",
        headers=auth(token),
        json={"feedback": "correct"},
    )
    assert feedback.status_code == 200
    assert feedback.json()["feedback"] == "correct"

    stats = client.get("/api/stats", headers=auth(token)).json()
    assert stats == {"total": 1, "correct": 1, "wrong": 0, "unsure": 0}

    bad_feedback = client.post(
        f"/api/records/{result['id']}/feedback",
        headers=auth(token),
        json={"feedback": "maybe"},
    )
    assert bad_feedback.status_code == 422

    missing = client.get("/api/records/999999", headers=auth(token))
    assert missing.status_code == 404
    assert missing.json()["detail"]["code"] == "not_found"


def test_demo_upload_validation(make_client, tmp_path):
    client = make_client()
    token = login(client)

    not_image = _upload(client, token, b"plain text is not an image", "note.txt")
    assert not_image.status_code == 415
    assert not_image.json()["detail"]["code"] == "unsupported_image_type"

    empty = _upload(client, token, b"", "empty.png")
    assert empty.status_code == 400
    assert empty.json()["detail"]["code"] == "empty_file"

    png = _png_bytes(tmp_path)
    unauth = client.post(
        "/api/inference", files={"file": ("synthetic.png", png, "image/png")}
    )
    assert unauth.status_code == 401


def test_upload_size_limit(make_client, tmp_path):
    client = make_client(max_upload_mb=1)
    token = login(client)
    oversized = b"\x89PNG\r\n\x1a\n" + b"\x00" * (1024 * 1024 + 8)
    response = _upload(client, token, oversized)
    assert response.status_code == 413
    assert response.json()["detail"]["code"] == "image_too_large"


def test_user_isolation_and_token_rotation(make_client, tmp_path):
    client = make_client()
    png = _png_bytes(tmp_path)

    token_a = login(client, "code-a")
    record_id = _upload(client, token_a, png).json()["id"]

    token_b = login(client, "code-b")
    listing_b = client.get("/api/records", headers=auth(token_b)).json()
    assert listing_b["total"] == 0
    assert client.get(f"/api/records/{record_id}", headers=auth(token_b)).status_code == 404
    cross_feedback = client.post(
        f"/api/records/{record_id}/feedback",
        headers=auth(token_b),
        json={"feedback": "wrong"},
    )
    assert cross_feedback.status_code == 404

    token_a2 = login(client, "code-a")
    assert client.get("/api/records", headers=auth(token_a)).status_code == 401
    listing_a2 = client.get("/api/records", headers=auth(token_a2)).json()
    assert listing_a2["total"] == 1
    assert listing_a2["items"][0]["id"] == record_id


def test_non_demo_login_without_wechat_is_503(make_client):
    client = make_client(demo_mode=False)
    response = client.post("/api/auth/login", json={"code": "any-code"})
    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "wechat_not_configured"


def test_non_demo_wechat_failure_does_not_fallback(make_client, monkeypatch, tmp_path):
    client = make_client(
        demo_mode=False,
        wx_appid="unit-test-appid",
        wx_secret="unit-test-placeholder",
    )

    def fail_exchange(settings, code):
        raise WeChatLoginError("simulated failure")

    monkeypatch.setattr("services.api.main.exchange_code_for_openid", fail_exchange)
    failed = client.post("/api/auth/login", json={"code": "some-code"})
    assert failed.status_code == 401
    assert failed.json()["detail"]["code"] == "wechat_login_failed"

    monkeypatch.setattr(
        "services.api.main.exchange_code_for_openid",
        lambda settings, code: "openid-unit-test",
    )
    ok = client.post("/api/auth/login", json={"code": "some-code"})
    assert ok.status_code == 200
    token = ok.json()["token"]

    png = _png_bytes(tmp_path)
    blocked = _upload(client, token, png)
    assert blocked.status_code == 503
    assert blocked.json()["detail"]["code"] == "model_not_configured"

    assert client.get("/api/records", headers=auth(token)).json()["total"] == 0
