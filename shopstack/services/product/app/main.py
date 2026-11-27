import os, time
from fastapi import FastAPI, HTTPException, Depends, Header
from pydantic import BaseModel, Field
from sqlalchemy import create_engine, String, select
from sqlalchemy.exc import SQLAlchemyError, IntegrityError
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker
from prometheus_fastapi_instrumentator import Instrumentator

ADMIN_KEY = os.getenv("ADMIN_KEY", "dev-admin-key")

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



class Product(Base):
    __tablename__ = "products"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True)
    description: Mapped[str] = mapped_column(String(500), default="")
    price_cents: Mapped[int]
    stock: Mapped[int]


class ProductIn(BaseModel):
    name: str
    description: str = ""
    price_cents: int = Field(gt=0)
    stock: int = Field(ge=0)


class Reserve(BaseModel):
    qty: int = Field(gt=0)


def to_dict(p: Product) -> dict:
    return {"id": p.id, "name": p.name, "description": p.description,
            "price_cents": p.price_cents, "stock": p.stock}


SEED = [
    ("Monstera deliciosa", "Split leaves, forgiving about water. 30 cm in a 14 cm pot.", 2800, 12),
    ("Snake plant", "Survives low light and long weekends away.", 1900, 20),
    ("Pothos, trailing", "Grows from a shelf to the floor in a year.", 1400, 25),
    ("Fiddle-leaf fig", "Wants bright light and a steady spot. Do not move it.", 4500, 6),
    ("Stoneware pot, 16 cm", "Glazed inside, with a drainage hole and saucer.", 2200, 30),
]

app = FastAPI(title="product-service")
Instrumentator().instrument(app).expose(app)
init_db()
with SessionLocal() as _db:
    for n, d, p, s in SEED:
        if _db.scalar(select(Product).where(Product.name == n)):
            continue
        try:
            _db.add(Product(name=n, description=d, price_cents=p, stock=s))
            _db.commit()
        except IntegrityError:  # another replica seeded it first
            _db.rollback()


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/products")
def list_products(db=Depends(get_db)):
    return [to_dict(p) for p in db.scalars(select(Product).order_by(Product.id))]


@app.get("/products/{pid}")
def get_product(pid: int, db=Depends(get_db)):
    p = db.get(Product, pid)
    if not p:
        raise HTTPException(404, "product not found")
    return to_dict(p)


@app.post("/products", status_code=201)
def create_product(body: ProductIn, x_admin_key: str = Header(None), db=Depends(get_db)):
    if x_admin_key != ADMIN_KEY:
        raise HTTPException(403, "admin key required")
    p = Product(**body.model_dump())
    db.add(p)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "a product with that name already exists")
    return to_dict(p)


@app.post("/products/{pid}/reserve")
def reserve(pid: int, body: Reserve, db=Depends(get_db)):
    p = db.scalar(select(Product).where(Product.id == pid).with_for_update())
    if not p:
        raise HTTPException(404, "product not found")
    if p.stock < body.qty:
        raise HTTPException(409, f"only {p.stock} left of {p.name}")
    p.stock -= body.qty
    db.commit()
    return to_dict(p)
