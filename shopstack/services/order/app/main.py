import os, time
import httpx, jwt
from fastapi import FastAPI, HTTPException, Depends, Header
from pydantic import BaseModel, Field
from sqlalchemy import create_engine, String, JSON, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker
from prometheus_fastapi_instrumentator import Instrumentator

SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-change-me")
PRODUCT_URL = os.getenv("PRODUCT_URL", "http://product:8000")

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./local.db")
engine = create_engine(DATABASE_URL, pool_pre_ping=True, pool_recycle=1800)
SessionLocal = sessionmaker(engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db():
    with SessionLocal() as db:
        yield db


def init_db():
    err = None
    for attempt in range(15):  # waits for MySQL; also covers replicas racing to create tables
        try:
            Base.metadata.create_all(engine)
            return
        except SQLAlchemyError as e:
            err = e
            time.sleep(2)
    raise RuntimeError("database not ready") from err



class Order(Base):
    __tablename__ = "orders"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int]
    total_cents: Mapped[int]
    status: Mapped[str] = mapped_column(String(20), default="placed")
    lines: Mapped[list] = mapped_column("line_items", JSON)


class Line(BaseModel):
    product_id: int
    qty: int = Field(gt=0)


class OrderIn(BaseModel):
    items: list[Line] = Field(min_length=1)


def current_user(authorization: str = Header(None)) -> int:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "sign in to continue")
    try:
        return int(jwt.decode(authorization[7:], SECRET_KEY, algorithms=["HS256"])["sub"])
    except jwt.PyJWTError:
        raise HTTPException(401, "invalid token")


def to_dict(o: Order) -> dict:
    return {"id": o.id, "total_cents": o.total_cents, "status": o.status, "lines": o.lines}


app = FastAPI(title="order-service")
Instrumentator().instrument(app).expose(app)
init_db()


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/orders", status_code=201)
def create_order(body: OrderIn, user_id: int = Depends(current_user), db=Depends(get_db)):
    lines, total = [], 0
    with httpx.Client(timeout=5) as c:
        for item in body.items:
            try:
                r = c.post(f"{PRODUCT_URL}/products/{item.product_id}/reserve", json={"qty": item.qty})
            except httpx.HTTPError:
                raise HTTPException(502, "product service unavailable")
            if r.status_code in (404, 409):
                raise HTTPException(r.status_code, r.json().get("detail", "could not reserve item"))
            if r.status_code != 200:
                raise HTTPException(502, "product service error")
            p = r.json()
            lines.append({"product_id": p["id"], "name": p["name"], "qty": item.qty, "unit_cents": p["price_cents"]})
            total += p["price_cents"] * item.qty
    order = Order(user_id=user_id, total_cents=total, lines=lines)
    db.add(order)
    db.commit()
    return to_dict(order)


@app.get("/orders")
def my_orders(user_id: int = Depends(current_user), db=Depends(get_db)):
    rows = db.scalars(select(Order).where(Order.user_id == user_id).order_by(Order.id.desc()))
    return [to_dict(o) for o in rows]
