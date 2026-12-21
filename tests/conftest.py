from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path
from typing import Any, Callable, Dict

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

# Keep the module-level FastAPI app import from touching the developer's
# local data directory. Tests always build isolated apps with tmp_path.
os.environ["TURTLEYE_DB_PATH"] = str(
    Path(tempfile.mkdtemp(prefix="turtleeye-import-")) / "import.db"
)
os.environ["TURTLEYE_DEMO_MODE"] = "true"

from fastapi.testclient import TestClient  # noqa: E402

from services.api.main import create_app  # noqa: E402
from services.api.settings import Settings  # noqa: E402

KNOWLEDGE_PATH = REPO_ROOT / "services" / "api" / "content" / "knowledge.json"


@pytest.fixture
def make_client(tmp_path: Path) -> Callable[..., TestClient]:
    clients = []

    def _make(**overrides: Any) -> TestClient:
        params: Dict[str, Any] = {
            "demo_mode": True,
            "database_path": tmp_path / "test.db",
            "knowledge_path": KNOWLEDGE_PATH,
        }
        params.update(overrides)
        app = create_app(Settings(**params))
        client = TestClient(app)
        clients.append(client)
        return client

    yield _make
    for client in clients:
        client.close()


def login(client: TestClient, code: str = "demo-code") -> str:
    response = client.post("/api/auth/login", json={"code": code})
    assert response.status_code == 200, response.text
    return response.json()["token"]


def auth(token: str) -> Dict[str, str]:
    return {"Authorization": f"Bearer {token}"}
