from fastapi.testclient import TestClient
from app.main import app


def test_health():
    assert TestClient(app).get("/health").json() == {"status": "ok"}


def test_unknown_service():
    assert TestClient(app).get("/api/nope").status_code == 404
