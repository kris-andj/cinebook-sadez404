import os

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from sqlalchemy import create_engine, text

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+psycopg://cinebook:cinebook-dev@localhost:5432/userdb",
)
engine = create_engine(DATABASE_URL, pool_pre_ping=True)

app = FastAPI(title="CineBook user-service", version="0.1.0")

SERVICE_NAME = "user-service"
OWNER = "Bor"


def not_implemented() -> JSONResponse:
    return JSONResponse(
        status_code=501, content={"error": "not implemented yet", "owner": OWNER}
    )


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


# TODO(Bor): create user in User DB, hash password
@app.post("/register")
def register():
    return not_implemented()


# TODO(Bor): verify credentials, return JWT
@app.post("/login")
def login():
    return not_implemented()


# TODO(Bor): fetch user from User DB
@app.get("/users/{user_id}")
def get_user(user_id: int):
    return not_implemented()


# TODO(Bor): list users (needed for the course's 2x GET rule)
@app.get("/users")
def list_users():
    return not_implemented()


# TODO(Bor): update user profile
@app.put("/users/{user_id}")
def update_user(user_id: int):
    return not_implemented()


# TODO(Bor): delete user account
@app.delete("/users/{user_id}")
def delete_user(user_id: int):
    return not_implemented()
