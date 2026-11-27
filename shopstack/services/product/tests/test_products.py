import uuid
from fastapi.testclient import TestClient
from app.main import app

c = TestClient(app)
ADMIN = {"X-Admin-Key": "dev-admin-key"}


def uniq(prefix):
    return f"{prefix}-{uuid.uuid4().hex[:6]}"


def test_list_has_seed_data_once():
    names = [p["name"] for p in c.get("/products").json()]
    assert len(names) >= 5 and len(names) == len(set(names))


def test_create_requires_admin_key():
    body = {"name": uniq("t"), "price_cents": 100, "stock": 1}
    assert c.post("/products", json=body).status_code == 403
    assert c.post("/products", json=body, headers=ADMIN).status_code == 201
    assert c.post("/products", json=body, headers=ADMIN).status_code == 409  # duplicate name


def test_reserve_decrements_and_blocks_oversell():
    p = c.post("/products", json={"name": uniq("limited"), "price_cents": 500, "stock": 2}, headers=ADMIN).json()
    assert c.post(f"/products/{p['id']}/reserve", json={"qty": 2}).json()["stock"] == 0
    assert c.post(f"/products/{p['id']}/reserve", json={"qty": 1}).status_code == 409
    assert c.post("/products/999999/reserve", json={"qty": 1}).status_code == 404
