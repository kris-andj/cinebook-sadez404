import hashlib
import os
import secrets
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError

from rabbit_logger import setup_logging

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+psycopg://cinebook:cinebook-dev@localhost:5432/userdb",
)
JWT_SECRET = os.getenv("JWT_SECRET", "dev-secret-change-me")
JWT_ALGORITHM = "HS256"
JWT_EXPIRES_IN = timedelta(hours=1)

engine = create_engine(DATABASE_URL, pool_pre_ping=True)

app = FastAPI(title="CineBook user-service", version="0.1.0")

SERVICE_NAME = "user-service"
OWNER = "Bor"
setup_logging(app, SERVICE_NAME)

USER_COLUMNS = "id, email, password_hash, full_name, created_at"


class RegisterRequest(BaseModel):
    email: str = Field(json_schema_extra={"example": "bor.silic@example.com"})
    password: str = Field(json_schema_extra={"example": "skrivnost123"})
    full_name: str = Field(json_schema_extra={"example": "Bor Silič"})


class LoginRequest(BaseModel):
    email: str = Field(json_schema_extra={"example": "bor.silic@example.com"})
    password: str = Field(json_schema_extra={"example": "skrivnost123"})


class UpdateUserRequest(BaseModel):
    email: str | None = Field(
        default=None, json_schema_extra={"example": "bor.nov@example.com"}
    )
    password: str | None = Field(
        default=None, json_schema_extra={"example": "novogeslo456"}
    )
    full_name: str | None = Field(
        default=None, json_schema_extra={"example": "Bor Silič"}
    )


class User(BaseModel):
    id: int = Field(json_schema_extra={"example": 1})
    email: str = Field(json_schema_extra={"example": "bor.silic@example.com"})
    full_name: str = Field(json_schema_extra={"example": "Bor Silič"})
    created_at: str = Field(
        json_schema_extra={"example": "2026-01-15T10:30:00+01:00"}
    )


class Token(BaseModel):
    access_token: str = Field(
        json_schema_extra={
            "example": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9."
            "eyJzdWIiOiIxIiwiZW1haWwiOiJib3Iuc2lsaWNAZXhhbXBsZS5jb20ifQ."
            "3f9c2a7e1b4d5c6e7f8091a2b3c4d5e6"
        }
    )
    token_type: str = Field(json_schema_extra={"example": "bearer"})


def require_token(request: Request, authorization: str = Header(default="")) -> dict:
    if not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=401,
            detail="Missing token. Send the header Authorization: Bearer <token>.",
        )
    try:
        payload = jwt.decode(
            authorization[7:],
            JWT_SECRET,
            algorithms=[JWT_ALGORITHM],
            options={"require": ["sub"]},
        )
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=401, detail="Token has expired. Please log in again."
        )
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token.")
    request.state.user_id = payload.get("sub")
    return payload


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode(), salt.encode(), 100_000
    ).hex()
    return f"{salt}${digest}"


def check_password(password: str, stored: str) -> bool:
    salt, digest = stored.split("$", 1)
    new_digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode(), salt.encode(), 100_000
    ).hex()
    return new_digest == digest


def user_to_dict(row) -> dict:
    return {
        "id": row.id,
        "email": row.email,
        "full_name": row.full_name,
        "created_at": row.created_at.isoformat(),
    }


def find_user(conn, user_id):
    return conn.execute(
        text(f"SELECT {USER_COLUMNS} FROM users WHERE id = :id"), {"id": user_id}
    ).first()


@app.get("/health")
def health():
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return {"status": "ok", "service": SERVICE_NAME, "database": "up"}
    except Exception:
        return JSONResponse(
            status_code=503,
            content={"status": "ok", "service": SERVICE_NAME, "database": "down"},
        )


@app.post(
    "/register",
    status_code=201,
    response_model=User,
    responses={
        409: {
            "description": "Email already registered",
            "content": {
                "application/json": {
                    "example": {"detail": "Email is already registered."}
                }
            },
        }
    },
)
def register(body: RegisterRequest):
    try:
        with engine.begin() as conn:
            row = conn.execute(
                text(
                    "INSERT INTO users (email, password_hash, full_name) "
                    "VALUES (:email, :password_hash, :full_name) "
                    f"RETURNING {USER_COLUMNS}"
                ),
                {
                    "email": body.email,
                    "password_hash": hash_password(body.password),
                    "full_name": body.full_name,
                },
            ).first()
    except IntegrityError:
        raise HTTPException(status_code=409, detail="Email is already registered.")
    return user_to_dict(row)


@app.post(
    "/login",
    response_model=Token,
    responses={
        401: {
            "description": "Wrong email or password",
            "content": {
                "application/json": {
                    "example": {"detail": "Wrong email or password."}
                }
            },
        }
    },
)
def login(body: LoginRequest):
    with engine.connect() as conn:
        row = conn.execute(
            text(f"SELECT {USER_COLUMNS} FROM users WHERE email = :email"),
            {"email": body.email},
        ).first()
    if row is None or not check_password(body.password, row.password_hash):
        raise HTTPException(status_code=401, detail="Wrong email or password.")
    now = datetime.now(timezone.utc)
    token = jwt.encode(
        {
            "sub": str(row.id),
            "email": row.email,
            "name": row.full_name,
            "iat": now,
            "exp": now + JWT_EXPIRES_IN,
        },
        JWT_SECRET,
        algorithm=JWT_ALGORITHM,
    )
    return {"access_token": token, "token_type": "bearer"}


@app.get("/users", response_model=list[User])
def list_users():
    with engine.connect() as conn:
        rows = conn.execute(text(f"SELECT {USER_COLUMNS} FROM users ORDER BY id"))
        return [user_to_dict(row) for row in rows]


@app.get(
    "/users/{user_id}",
    response_model=User,
    responses={
        404: {
            "description": "User not found",
            "content": {
                "application/json": {"example": {"detail": "User not found."}}
            },
        }
    },
)
def get_user(user_id: int):
    with engine.connect() as conn:
        row = find_user(conn, user_id)
    if row is None:
        raise HTTPException(status_code=404, detail="User not found.")
    return user_to_dict(row)


@app.put(
    "/users/{user_id}",
    response_model=User,
    responses={
        401: {
            "description": "Missing or invalid token",
            "content": {
                "application/json": {"example": {"detail": "Invalid token."}}
            },
        },
        404: {
            "description": "User not found",
            "content": {
                "application/json": {"example": {"detail": "User not found."}}
            },
        },
        409: {
            "description": "Email already registered",
            "content": {
                "application/json": {
                    "example": {"detail": "Email is already registered."}
                }
            },
        },
    },
)
def update_user(
    user_id: int, body: UpdateUserRequest, token: dict = Depends(require_token)
):
    changes = body.model_dump(exclude_unset=True)
    try:
        with engine.begin() as conn:
            row = find_user(conn, user_id)
            if row is None:
                raise HTTPException(status_code=404, detail="User not found.")
            new_email = changes.get("email", row.email)
            new_full_name = changes.get("full_name", row.full_name)
            if changes.get("password"):
                new_password_hash = hash_password(changes["password"])
            else:
                new_password_hash = row.password_hash
            row = conn.execute(
                text(
                    "UPDATE users SET email = :email, full_name = :full_name, "
                    "password_hash = :password_hash "
                    f"WHERE id = :id RETURNING {USER_COLUMNS}"
                ),
                {
                    "email": new_email,
                    "full_name": new_full_name,
                    "password_hash": new_password_hash,
                    "id": user_id,
                },
            ).first()
    except IntegrityError:
        raise HTTPException(status_code=409, detail="Email is already registered.")
    return user_to_dict(row)


@app.delete(
    "/users/{user_id}",
    status_code=204,
    responses={
        401: {
            "description": "Missing or invalid token",
            "content": {
                "application/json": {"example": {"detail": "Invalid token."}}
            },
        },
        404: {
            "description": "User not found",
            "content": {
                "application/json": {"example": {"detail": "User not found."}}
            },
        }
    },
)
def delete_user(user_id: int, token: dict = Depends(require_token)):
    with engine.begin() as conn:
        deleted = conn.execute(
            text("DELETE FROM users WHERE id = :id"), {"id": user_id}
        ).rowcount
    if deleted == 0:
        raise HTTPException(status_code=404, detail="User not found.")
    return None
