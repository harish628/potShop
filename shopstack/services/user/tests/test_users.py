import uuid
from fastapi.testclient import TestClient
from app.main import app

c = TestClient(app)


def test_register_login_me():
    email = f"{uuid.uuid4().hex[:8]}@example.com"
    assert c.post("/users/register", json={"email": email, "password": "supersecret"}).status_code == 201
    assert c.post("/users/register", json={"email": email, "password": "supersecret"}).status_code == 409
    token = c.post("/users/login", json={"email": email, "password": "supersecret"}).json()["access_token"]
    me = c.get("/users/me", headers={"Authorization": f"Bearer {token}"}).json()
    assert me["email"] == email


def test_bad_login():
    assert c.post("/users/login", json={"email": "x@y.z", "password": "nope-nope"}).status_code == 401


def test_rejects_bad_email_and_short_password():
    assert c.post("/users/register", json={"email": "nope", "password": "supersecret"}).status_code == 422
    assert c.post("/users/register", json={"email": "ok@example.com", "password": "short"}).status_code == 422
