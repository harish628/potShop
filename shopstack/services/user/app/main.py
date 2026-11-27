import os, time, hmac, hashlib, secrets
from datetime import datetime, timedelta, timezone
import jwt
from fastapi import FastAPI, HTTPException, Depends, Header
from pydantic import BaseModel
from sqlalchemy import create_engine, String, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker
from prometheus_fastapi_instrumentator import Instrumentator

SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-change-me")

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



class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))


class Credentials(BaseModel):
    email: str
    password: str


def hash_pw(pw: str, salt: str | None = None) -> str:
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", pw.encode(), bytes.fromhex(salt), 200_000).hex()
    return f"{salt}${digest}"


def check_pw(pw: str, stored: str) -> bool:
    salt, _ = stored.split("$")
    return hmac.compare_digest(hash_pw(pw, salt), stored)


app = FastAPI(title="user-service")
Instrumentator().instrument(app).expose(app)
init_db()


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/users/register", status_code=201)
def register(body: Credentials, db=Depends(get_db)):
    if "@" not in body.email or len(body.email) > 255:
        raise HTTPException(422, "enter a valid email address")
    if len(body.password) < 8:
        raise HTTPException(422, "password must be at least 8 characters")
    if db.scalar(select(User).where(User.email == body.email.lower())):
        raise HTTPException(409, "email already registered")
    user = User(email=body.email.lower(), password_hash=hash_pw(body.password))
    db.add(user)
    db.commit()
    return {"id": user.id, "email": user.email}


@app.post("/users/login")
def login(body: Credentials, db=Depends(get_db)):
    user = db.scalar(select(User).where(User.email == body.email.lower()))
    if not user or not check_pw(body.password, user.password_hash):
        raise HTTPException(401, "wrong email or password")
    exp = datetime.now(timezone.utc) + timedelta(hours=1)
    token = jwt.encode({"sub": str(user.id), "email": user.email, "exp": exp}, SECRET_KEY, "HS256")
    return {"access_token": token, "token_type": "bearer"}


@app.get("/users/me")
def me(authorization: str = Header(None)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "missing token")
    try:
        claims = jwt.decode(authorization[7:], SECRET_KEY, algorithms=["HS256"])
    except jwt.PyJWTError:
        raise HTTPException(401, "invalid token")
    return {"id": int(claims["sub"]), "email": claims["email"]}
