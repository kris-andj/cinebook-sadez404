import json
import os
import secrets
import urllib.error
import urllib.request
from functools import wraps
from pathlib import Path

import jwt
from flask import Flask, abort, g, jsonify, request
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError
from werkzeug.exceptions import HTTPException

from rabbit_logger import setup_logging

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+psycopg://cinebook:cinebook-dev@localhost:5432/halldb",
)
MOVIE_SERVICE_URL = os.getenv("MOVIE_SERVICE_URL", "http://movie-service:8000")
LOCK_MINUTES = 5

engine = create_engine(DATABASE_URL, pool_pre_ping=True, pool_size=5)

JWT_SECRET = os.getenv("JWT_SECRET", "dev-secret-change-me")
JWT_ALGORITHM = "HS256"

app = Flask(__name__)

SERVICE_NAME = "hall-seat-service"
OWNER = "Kristina"
setup_logging(app, SERVICE_NAME)
OPENAPI = json.loads((Path(__file__).parent / "openapi.json").read_text(encoding="utf-8"))

SWAGGER_HTML = """<!doctype html>
<html>
<head>
<meta charset="utf-8">
<title>{title}</title>
<link rel="stylesheet" href="https://unpkg.com/swagger-ui-dist@5.17.14/swagger-ui.css">
</head>
<body>
<div id="swagger-ui"></div>
<script src="https://unpkg.com/swagger-ui-dist@5.17.14/swagger-ui-bundle.js"></script>
<script>SwaggerUIBundle({{ url: "/openapi.json", dom_id: "#swagger-ui" }});</script>
</body>
</html>"""

HALL_COLUMNS = "id, name, rows, seats_per_row"


@app.errorhandler(HTTPException)
def handle_error(e):
    return jsonify({"error": e.description}), e.code


def require_token(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        header = request.headers.get("Authorization", "")
        if not header.startswith("Bearer "):
            abort(401, "Missing token. Send the header Authorization: Bearer <token>.")
        try:
            payload = jwt.decode(
                header[7:],
                JWT_SECRET,
                algorithms=[JWT_ALGORITHM],
                options={"require": ["sub"]},
            )
        except jwt.ExpiredSignatureError:
            abort(401, "Token has expired. Please log in again.")
        except jwt.InvalidTokenError:
            abort(401, "Invalid token.")
        g.user_id = payload["sub"]
        g.user_name = payload.get("name")
        return view(*args, **kwargs)

    return wrapper


def hall_to_dict(row):
    return {
        "id": row.id,
        "name": row.name,
        "rows": row.rows,
        "seats_per_row": row.seats_per_row,
    }


def seat_to_dict(row):
    return {"id": row.id, "row": row.seat_row, "number": row.seat_number}


def read_body(*required):
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        abort(400, "Request body must be a JSON object.")
    for field in required:
        if data.get(field) in (None, ""):
            abort(400, f"Missing field '{field}'.")
    return data


def read_int(data, field, largest=None):
    value = data.get(field)
    if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
        abort(400, f"Field '{field}' must be a positive whole number.")
    if largest is not None and value > largest:
        abort(400, f"Field '{field}' can be at most {largest}.")
    return value


def read_seat_request():
    data = read_body("screening_id", "seat_ids")
    screening_id = read_int(data, "screening_id")
    seat_ids = data["seat_ids"]
    if not isinstance(seat_ids, list) or not all(
        isinstance(s, int) and not isinstance(s, bool) for s in seat_ids
    ):
        abort(400, "Field 'seat_ids' must be a list of seat IDs.")
    return screening_id, sorted(set(seat_ids))


def get_screening(screening_id):
    url = f"{MOVIE_SERVICE_URL}/screenings/{screening_id}"
    try:
        upstream_request = urllib.request.Request(url, headers={"X-Correlation-ID": g.correlation_id})
        with urllib.request.urlopen(upstream_request, timeout=3) as response:
            return json.load(response)
    except urllib.error.HTTPError as e:
        if e.code == 404:
            abort(404, "Screening not found.")
        abort(503, "movie-service returned an error.")
    except (urllib.error.URLError, TimeoutError):
        abort(503, "movie-service is not reachable.")


def find_hall(conn, hall_id):
    row = conn.execute(
        text(f"SELECT {HALL_COLUMNS} FROM halls WHERE id = :id"), {"id": hall_id}
    ).first()
    if row is None:
        abort(404, "Hall not found.")
    return row


@app.get("/health")
def health():
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return jsonify({"status": "ok", "service": SERVICE_NAME, "database": "up"})
    except Exception:
        return (
            jsonify({"status": "ok", "service": SERVICE_NAME, "database": "down"}),
            503,
        )


@app.get("/openapi.json")
def openapi():
    return jsonify(OPENAPI)


@app.get("/docs")
def docs():
    return SWAGGER_HTML.format(title=OPENAPI["info"]["title"])


@app.get("/halls")
def list_halls():
    with engine.connect() as conn:
        rows = conn.execute(text(f"SELECT {HALL_COLUMNS} FROM halls ORDER BY id"))
        return jsonify([hall_to_dict(row) for row in rows])


@app.get("/halls/<int:hall_id>")
def get_hall(hall_id):
    with engine.connect() as conn:
        hall = hall_to_dict(find_hall(conn, hall_id))
        seats = conn.execute(
            text(
                "SELECT id, seat_row, seat_number FROM seats WHERE hall_id = :id "
                "ORDER BY seat_row, seat_number"
            ),
            {"id": hall_id},
        )
        hall["seats"] = [seat_to_dict(seat) for seat in seats]
    return jsonify(hall)


@app.post("/halls")
@require_token
def add_hall():
    data = read_body("name", "rows", "seats_per_row")
    params = {
        "name": data["name"],
        "rows": read_int(data, "rows", largest=26),
        "seats_per_row": read_int(data, "seats_per_row", largest=50),
    }
    with engine.begin() as conn:
        row = conn.execute(
            text(
                "INSERT INTO halls (name, rows, seats_per_row) "
                f"VALUES (:name, :rows, :seats_per_row) RETURNING {HALL_COLUMNS}"
            ),
            params,
        ).first()
        conn.execute(
            text(
                "INSERT INTO seats (hall_id, seat_row, seat_number) "
                "SELECT :hall_id, chr(65 + r), s "
                "FROM generate_series(0, :rows - 1) AS r "
                "CROSS JOIN generate_series(1, :seats_per_row) AS s"
            ),
            {"hall_id": row.id, "rows": row.rows, "seats_per_row": row.seats_per_row},
        )
    return jsonify(hall_to_dict(row)), 201


@app.put("/halls/<int:hall_id>")
@require_token
def update_hall(hall_id):
    data = read_body("name")
    with engine.begin() as conn:
        row = conn.execute(
            text(f"UPDATE halls SET name = :name WHERE id = :id RETURNING {HALL_COLUMNS}"),
            {"id": hall_id, "name": data["name"]},
        ).first()
    if row is None:
        abort(404, "Hall not found.")
    return jsonify(hall_to_dict(row))


@app.delete("/halls/<int:hall_id>")
@require_token
def delete_hall(hall_id):
    with engine.begin() as conn:
        deleted = conn.execute(
            text("DELETE FROM halls WHERE id = :id"), {"id": hall_id}
        ).rowcount
    if deleted == 0:
        abort(404, "Hall not found.")
    return "", 204


@app.delete("/seats/<int:seat_id>")
@require_token
def delete_seat(seat_id):
    with engine.begin() as conn:
        deleted = conn.execute(
            text("DELETE FROM seats WHERE id = :id"), {"id": seat_id}
        ).rowcount
    if deleted == 0:
        abort(404, "Seat not found.")
    return "", 204


@app.get("/screenings/<int:screening_id>/seats")
def screening_seats(screening_id):
    screening = get_screening(screening_id)
    with engine.connect() as conn:
        hall = find_hall(conn, screening["hall_id"])
        rows = conn.execute(
            text(
                "SELECT s.id, s.seat_row, s.seat_number, "
                "CASE WHEN l.locked_until = 'infinity' THEN 'occupied' "
                "WHEN l.locked_until > now() THEN 'locked' ELSE 'free' END AS status "
                "FROM seats s LEFT JOIN seat_locks l "
                "ON l.seat_id = s.id AND l.screening_id = :screening_id "
                "WHERE s.hall_id = :hall_id ORDER BY s.seat_row, s.seat_number"
            ),
            {"screening_id": screening_id, "hall_id": hall.id},
        )
        seats = [dict(seat_to_dict(row), status=row.status) for row in rows]
    return jsonify(
        {"screening_id": screening_id, "hall": hall_to_dict(hall), "seats": seats}
    )


@app.post("/seats/lock")
@require_token
def lock_seats():
    screening_id, seat_ids = read_seat_request()
    if not seat_ids:
        abort(400, "Choose at least one seat.")
    screening = get_screening(screening_id)
    lock_token = secrets.token_hex(16)
    try:
        with engine.begin() as conn:
            found = conn.execute(
                text("SELECT count(*) FROM seats WHERE hall_id = :hall_id AND id = ANY(:ids)"),
                {"hall_id": screening["hall_id"], "ids": seat_ids},
            ).scalar_one()
            if found != len(seat_ids):
                abort(400, "Some seats do not exist or are not in this screening's hall.")
            conn.execute(
                text(
                    "DELETE FROM seat_locks WHERE screening_id = :screening_id "
                    "AND seat_id = ANY(:ids) AND locked_until <= now()"
                ),
                {"screening_id": screening_id, "ids": seat_ids},
            )
            locked_until = conn.execute(
                text(
                    "INSERT INTO seat_locks (screening_id, seat_id, lock_token, locked_until) "
                    "SELECT :screening_id, seat_id, :token, "
                    "now() + make_interval(mins => :minutes) "
                    "FROM unnest(CAST(:ids AS int[])) AS seat_id RETURNING locked_until"
                ),
                {
                    "screening_id": screening_id,
                    "token": lock_token,
                    "minutes": LOCK_MINUTES,
                    "ids": seat_ids,
                },
            ).scalars().first()
    except IntegrityError:
        abort(409, "Some seats are already locked or occupied.")
    return (
        jsonify(
            {
                "lock_token": lock_token,
                "user_id": g.user_id,
                "screening_id": screening_id,
                "seat_ids": seat_ids,
                "locked_until": locked_until.isoformat(),
            }
        ),
        201,
    )


@app.put("/seats/confirm")
@require_token
def confirm_seats():
    screening_id, seat_ids = read_seat_request()
    with engine.begin() as conn:
        confirmed = conn.execute(
            text(
                "UPDATE seat_locks SET locked_until = 'infinity' "
                "WHERE screening_id = :screening_id AND seat_id = ANY(:ids) "
                "AND locked_until > now()"
            ),
            {"screening_id": screening_id, "ids": seat_ids},
        ).rowcount
        if confirmed != len(seat_ids):
            abort(409, "The lock has expired or does not exist for some seats.")
    return jsonify(
        {
            "screening_id": screening_id,
            "seat_ids": seat_ids,
            "status": "occupied",
            "user_id": g.user_id,
        }
    )


@app.post("/seats/release")
@require_token
def release_seats():
    screening_id, seat_ids = read_seat_request()
    with engine.begin() as conn:
        released = conn.execute(
            text(
                "DELETE FROM seat_locks WHERE screening_id = :screening_id "
                "AND seat_id = ANY(:ids)"
            ),
            {"screening_id": screening_id, "ids": seat_ids},
        ).rowcount
    return jsonify({"screening_id": screening_id, "released": released})