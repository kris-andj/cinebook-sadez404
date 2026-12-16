import os

import httpx
import jwt
from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy import create_engine, text

from rabbit_logger import CORRELATION_HEADER, correlation_id_var, setup_logging

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+psycopg://cinebook:cinebook-dev@localhost:5432/reservationdb",
)
USER_SERVICE_URL = os.getenv("USER_SERVICE_URL", "http://localhost:8001")
MOVIE_SERVICE_URL = os.getenv("MOVIE_SERVICE_URL", "http://localhost:8003")
HALL_SEAT_SERVICE_URL = os.getenv("HALL_SEAT_SERVICE_URL", "http://localhost:8004")
JWT_SECRET = os.getenv("JWT_SECRET", "dev-secret-change-me")
JWT_ALGORITHM = "HS256"

engine = create_engine(DATABASE_URL, pool_pre_ping=True)
http = httpx.Client(timeout=2.0)

app = FastAPI(title="CineBook reservation-service", version="0.1.0")

SERVICE_NAME = "reservation-service"
OWNER = "Bor"
setup_logging(app, SERVICE_NAME)

RES_COLUMNS = "id, user_id, screening_id, seat_ids, status, total_price, created_at"


class CreateReservationRequest(BaseModel):
    user_id: int = Field(default=1, json_schema_extra={"example": 1})
    screening_id: int = Field(default=1, json_schema_extra={"example": 1})
    seat_ids: list[int] = Field(
        default=[1], json_schema_extra={"example": [5, 6]}
    )


class UpdateReservationRequest(BaseModel):
    screening_id: int | None = Field(
        default=None, json_schema_extra={"example": 2}
    )
    seat_ids: list[int] | None = Field(
        default=None, json_schema_extra={"example": [7, 8]}
    )


class Reservation(BaseModel):
    id: int = Field(json_schema_extra={"example": 1})
    user_id: int = Field(json_schema_extra={"example": 1})
    screening_id: int = Field(json_schema_extra={"example": 1})
    seat_ids: list[int] = Field(json_schema_extra={"example": [5, 6]})
    status: str = Field(json_schema_extra={"example": "pending"})
    total_price: float = Field(json_schema_extra={"example": 17.0})
    created_at: str = Field(
        json_schema_extra={"example": "2026-01-15T10:30:00+01:00"}
    )


def require_token(request: Request, authorization: str = Header(default="")) -> str:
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
    return authorization


def _upstream(method: str, url: str, service: str, **kwargs) -> httpx.Response:
    headers = dict(kwargs.pop("headers", None) or {})
    correlation_id = correlation_id_var.get()
    if correlation_id:
        headers.setdefault(CORRELATION_HEADER, correlation_id)
    kwargs["headers"] = headers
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


def lock_seats(payload: dict, authorization: str) -> httpx.Response:
    return _upstream(
        "POST",
        f"{HALL_SEAT_SERVICE_URL}/seats/lock",
        "hall-seat-service",
        json=payload,
        headers={"Authorization": authorization},
    )


def confirm_seats(payload: dict, authorization: str) -> httpx.Response:
    return _upstream(
        "PUT",
        f"{HALL_SEAT_SERVICE_URL}/seats/confirm",
        "hall-seat-service",
        json=payload,
        headers={"Authorization": authorization},
    )


def release_seats(payload: dict, authorization: str) -> httpx.Response:
    return _upstream(
        "POST",
        f"{HALL_SEAT_SERVICE_URL}/seats/release",
        "hall-seat-service",
        json=payload,
        headers={"Authorization": authorization},
    )


def check_upstream(resp: httpx.Response, service: str) -> dict:
    if resp.status_code >= 400:
        try:
            detail = resp.json().get("error", f"{service} returned an error")
        except Exception:
            detail = f"{service} returned an error"
        raise HTTPException(status_code=resp.status_code, detail=detail)
    return resp.json()


def reservation_to_dict(row) -> dict:
    return {
        "id": row.id,
        "user_id": row.user_id,
        "screening_id": row.screening_id,
        "seat_ids": list(row.seat_ids),
        "status": row.status,
        "total_price": float(row.total_price),
        "created_at": row.created_at.isoformat(),
    }


def find_reservation(conn, reservation_id):
    return conn.execute(
        text(f"SELECT {RES_COLUMNS} FROM reservations WHERE id = :id"),
        {"id": reservation_id},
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
    "/reservations",
    status_code=201,
    responses={
        201: {
            "description": "Reservation created; seats are locked for 5 minutes",
            "content": {
                "application/json": {
                    "example": {
                        "id": 1,
                        "user_id": 1,
                        "screening_id": 1,
                        "seat_ids": [5, 6],
                        "status": "pending",
                        "total_price": 17.0,
                        "created_at": "2026-01-15T10:30:00+01:00",
                        "lock_token": "3f9c2a7e1b4d5c6e7f8091a2b3c4d5e6",
                    }
                }
            },
        },
        400: {
            "description": "No seats chosen",
            "content": {
                "application/json": {
                    "example": {"detail": "Choose at least one seat."}
                }
            },
        },
        401: {
            "description": "Missing or invalid token",
            "content": {
                "application/json": {"example": {"detail": "Invalid token."}}
            },
        },
        404: {
            "description": "User or screening not found",
            "content": {
                "application/json": {"example": {"detail": "User not found."}}
            },
        },
        409: {
            "description": "Seats already locked or occupied",
            "content": {
                "application/json": {
                    "example": {
                        "detail": "Some seats are already locked or occupied."
                    }
                }
            },
        },
        503: {
            "description": "An upstream service is not reachable",
            "content": {
                "application/json": {
                    "example": {
                        "detail": "upstream hall-seat-service not implemented yet"
                    }
                }
            },
        },
    },
)
def create_reservation(
    body: CreateReservationRequest, authorization: str = Depends(require_token)
):
    seat_ids = sorted(set(body.seat_ids))
    if not seat_ids:
        raise HTTPException(status_code=400, detail="Choose at least one seat.")

    check_upstream(verify_user(body.user_id), "user-service")
    screening = check_upstream(get_screening(body.screening_id), "movie-service")
    lock = check_upstream(
        lock_seats(
            {"screening_id": body.screening_id, "seat_ids": seat_ids}, authorization
        ),
        "hall-seat-service",
    )

    price = float(screening.get("price", 0))
    total_price = round(price * len(seat_ids), 2)
    with engine.begin() as conn:
        row = conn.execute(
            text(
                "INSERT INTO reservations (user_id, screening_id, seat_ids, status, total_price) "
                "VALUES (:user_id, :screening_id, :seat_ids, 'pending', :total_price) "
                f"RETURNING {RES_COLUMNS}"
            ),
            {
                "user_id": body.user_id,
                "screening_id": body.screening_id,
                "seat_ids": seat_ids,
                "total_price": total_price,
            },
        ).first()
    result = reservation_to_dict(row)
    result["lock_token"] = lock.get("lock_token")
    return result


@app.post(
    "/reservations/{reservation_id}/pay",
    response_model=Reservation,
    responses={
        401: {
            "description": "Missing or invalid token",
            "content": {
                "application/json": {"example": {"detail": "Invalid token."}}
            },
        },
        404: {
            "description": "Reservation not found",
            "content": {
                "application/json": {
                    "example": {"detail": "Reservation not found."}
                }
            },
        },
        409: {
            "description": "Already paid or lock expired",
            "content": {
                "application/json": {
                    "example": {"detail": "Reservation is already paid."}
                }
            },
        },
    },
)
def pay_reservation(
    reservation_id: int, authorization: str = Depends(require_token)
):
    with engine.begin() as conn:
        row = find_reservation(conn, reservation_id)
        if row is None:
            raise HTTPException(status_code=404, detail="Reservation not found.")
        if row.status == "paid":
            raise HTTPException(status_code=409, detail="Reservation is already paid.")
        check_upstream(
            confirm_seats(
                {"screening_id": row.screening_id, "seat_ids": list(row.seat_ids)},
                authorization,
            ),
            "hall-seat-service",
        )
        row = conn.execute(
            text(
                "UPDATE reservations SET status = 'paid' "
                f"WHERE id = :id RETURNING {RES_COLUMNS}"
            ),
            {"id": reservation_id},
        ).first()
    return reservation_to_dict(row)


@app.get("/reservations/me", response_model=list[Reservation])
def my_reservations(user_id: int = 1):
    with engine.connect() as conn:
        rows = conn.execute(
            text(
                f"SELECT {RES_COLUMNS} FROM reservations "
                "WHERE user_id = :user_id ORDER BY id"
            ),
            {"user_id": user_id},
        )
        return [reservation_to_dict(row) for row in rows]


@app.get(
    "/reservations/{reservation_id}",
    response_model=Reservation,
    responses={
        404: {
            "description": "Reservation not found",
            "content": {
                "application/json": {
                    "example": {"detail": "Reservation not found."}
                }
            },
        }
    },
)
def get_reservation(reservation_id: int):
    with engine.connect() as conn:
        row = find_reservation(conn, reservation_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Reservation not found.")
    return reservation_to_dict(row)


@app.put(
    "/reservations/{reservation_id}",
    response_model=Reservation,
    responses={
        400: {
            "description": "No seats chosen",
            "content": {
                "application/json": {
                    "example": {"detail": "Choose at least one seat."}
                }
            },
        },
        401: {
            "description": "Missing or invalid token",
            "content": {
                "application/json": {"example": {"detail": "Invalid token."}}
            },
        },
        404: {
            "description": "Reservation not found",
            "content": {
                "application/json": {
                    "example": {"detail": "Reservation not found."}
                }
            },
        },
    },
)
def update_reservation(
    reservation_id: int,
    body: UpdateReservationRequest,
    authorization: str = Depends(require_token),
):
    changes = body.model_dump(exclude_unset=True)
    with engine.begin() as conn:
        row = find_reservation(conn, reservation_id)
        if row is None:
            raise HTTPException(status_code=404, detail="Reservation not found.")
        new_screening_id = changes.get("screening_id", row.screening_id)
        new_seat_ids = changes.get("seat_ids", list(row.seat_ids))
        if "seat_ids" in changes and not new_seat_ids:
            raise HTTPException(status_code=400, detail="Choose at least one seat.")
        row = conn.execute(
            text(
                "UPDATE reservations SET screening_id = :screening_id, "
                f"seat_ids = :seat_ids WHERE id = :id RETURNING {RES_COLUMNS}"
            ),
            {
                "screening_id": new_screening_id,
                "seat_ids": new_seat_ids,
                "id": reservation_id,
            },
        ).first()
    return reservation_to_dict(row)


@app.delete(
    "/reservations/{reservation_id}",
    status_code=204,
    responses={
        401: {
            "description": "Missing or invalid token",
            "content": {
                "application/json": {"example": {"detail": "Invalid token."}}
            },
        },
        404: {
            "description": "Reservation not found",
            "content": {
                "application/json": {
                    "example": {"detail": "Reservation not found."}
                }
            },
        }
    },
)
def cancel_reservation(
    reservation_id: int, authorization: str = Depends(require_token)
):
    with engine.begin() as conn:
        row = find_reservation(conn, reservation_id)
        if row is None:
            raise HTTPException(status_code=404, detail="Reservation not found.")
        try:
            release_seats(
                {"screening_id": row.screening_id, "seat_ids": list(row.seat_ids)},
                authorization,
            )
        except HTTPException:
            pass
        conn.execute(
            text("DELETE FROM reservations WHERE id = :id"), {"id": reservation_id}
        )
    return None
