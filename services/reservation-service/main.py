import os

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from sqlalchemy import create_engine, text

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+psycopg://cinebook:cinebook-dev@localhost:5432/reservationdb",
)
USER_SERVICE_URL = os.getenv("USER_SERVICE_URL", "http://localhost:8001")
MOVIE_SERVICE_URL = os.getenv("MOVIE_SERVICE_URL", "http://localhost:8003")
HALL_SEAT_SERVICE_URL = os.getenv("HALL_SEAT_SERVICE_URL", "http://localhost:8004")

engine = create_engine(DATABASE_URL, pool_pre_ping=True)
http = httpx.Client(timeout=2.0)

app = FastAPI(title="CineBook reservation-service", version="0.1.0")

SERVICE_NAME = "reservation-service"
OWNER = "Bor"


def not_implemented() -> JSONResponse:
    return JSONResponse(
        status_code=501, content={"error": "not implemented yet", "owner": OWNER}
    )


def _upstream(method: str, url: str, service: str, **kwargs) -> httpx.Response:
    try:
        resp = http.request(method, url, **kwargs)
    except httpx.HTTPError:
        raise HTTPException(
            status_code=503, detail=f"upstream {service} not implemented yet"
        )
    if resp.status_code == 501:
        raise HTTPException(
            status_code=503, detail=f"upstream {service} not implemented yet"
        )
    return resp


def verify_user(user_id: int) -> httpx.Response:
    return _upstream("GET", f"{USER_SERVICE_URL}/users/{user_id}", "user-service")


def get_screening(screening_id: int) -> httpx.Response:
    return _upstream(
        "GET", f"{MOVIE_SERVICE_URL}/screenings/{screening_id}", "movie-service"
    )


def lock_seats(payload: dict) -> httpx.Response:
    return _upstream(
        "POST", f"{HALL_SEAT_SERVICE_URL}/seats/lock", "hall-seat-service", json=payload
    )


def release_seats(payload: dict) -> httpx.Response:
    return _upstream(
        "POST",
        f"{HALL_SEAT_SERVICE_URL}/seats/release",
        "hall-seat-service",
        json=payload,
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


# TODO(Bor): call verify_user, get_screening, lock_seats, then save to Reservation DB
@app.post("/reservations")
async def create_reservation(request: Request):
    try:
        body = await request.json()
    except Exception:
        body = {}
    if not isinstance(body, dict):
        body = {}
    user_id = body.get("user_id", 1)
    screening_id = body.get("screening_id", 1)
    seat_ids = body.get("seat_ids", [1])
    verify_user(user_id)
    get_screening(screening_id)
    lock_seats({"screening_id": screening_id, "seat_ids": seat_ids})
    return not_implemented()


# TODO(Bor): simulated payment, set status to paid
@app.post("/reservations/{reservation_id}/pay")
def pay_reservation(reservation_id: int):
    return not_implemented()


# TODO(Bor): current user's reservations
@app.get("/reservations/me")
def my_reservations():
    return not_implemented()


# TODO(Bor): fetch one reservation
@app.get("/reservations/{reservation_id}")
def get_reservation(reservation_id: int):
    return not_implemented()


# TODO(Bor): update a reservation (e.g. seats)
@app.put("/reservations/{reservation_id}")
def update_reservation(reservation_id: int):
    return not_implemented()


# TODO(Bor): cancel reservation, release_seats
@app.delete("/reservations/{reservation_id}")
def cancel_reservation(reservation_id: int):
    return not_implemented()
