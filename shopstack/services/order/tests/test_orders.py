import jwt
from fastapi.testclient import TestClient
from app.main import app, SECRET_KEY

c = TestClient(app)


def test_requires_auth():
    assert c.post("/orders", json={"items": [{"product_id": 1, "qty": 1}]}).status_code == 401


def test_empty_order_rejected():
    token = jwt.encode({"sub": "1"}, SECRET_KEY, "HS256")
    r = c.post("/orders", json={"items": []}, headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 422


def test_lists_own_orders_empty():
    token = jwt.encode({"sub": "999"}, SECRET_KEY, "HS256")
    assert c.get("/orders", headers={"Authorization": f"Bearer {token}"}).json() == []
