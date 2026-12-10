import json
import os
from datetime import datetime
from functools import wraps
from pathlib import Path

import jwt
from flask import Flask, abort, g, jsonify, request
from sqlalchemy import create_engine, text
from werkzeug.exceptions import HTTPException

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+psycopg://cinebook:cinebook-dev@localhost:5432/moviedb",
)
engine = create_engine(DATABASE_URL, pool_pre_ping=True, pool_size=5)

JWT_SECRET = os.getenv("JWT_SECRET", "dev-secret-change-me")
JWT_ALGORITHM = "HS256"

app = Flask(__name__)
app.logger.setLevel("INFO")

SERVICE_NAME = "movie-service"
OWNER = "Kristina"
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

MOVIE_COLUMNS = "id, title, genre, duration_min, description, created_at"
SCREENING_QUERY = """
    SELECT s.id, s.movie_id, m.title AS movie_title, s.hall_id, s.starts_at, s.price
    FROM screenings s JOIN movies m ON m.id = s.movie_id
"""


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
        app.logger.info(
            "user %s (%s): %s %s", g.user_id, g.user_name, request.method, request.path
        )
        return view(*args, **kwargs)

    return wrapper


def movie_to_dict(row):
    return {
        "id": row.id,
        "title": row.title,
        "genre": row.genre,
        "duration_min": row.duration_min,
        "description": row.description,
        "created_at": row.created_at.isoformat(),
    }


def screening_to_dict(row):
    return {
        "id": row.id,
        "movie_id": row.movie_id,
        "movie_title": row.movie_title,
        "hall_id": row.hall_id,
        "starts_at": row.starts_at.isoformat(),
        "price": float(row.price),
    }


def read_body(*required):
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        abort(400, "Request body must be a JSON object.")
    for field in required:
        if data.get(field) in (None, ""):
            abort(400, f"Missing field '{field}'.")
    return data


def read_int(data, field):
    value = data.get(field)
    if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
        abort(400, f"Field '{field}' must be a positive whole number.")
    return value


def read_price(data):
    value = data.get("price", 8.50)
    if not isinstance(value, (int, float)) or isinstance(value, bool) or value < 0:
        abort(400, "Field 'price' must be a number, 0 or more.")
    return value


def read_time(data):
    try:
        return datetime.fromisoformat(data["starts_at"])
    except (TypeError, ValueError):
        abort(400, "Field 'starts_at' must look like 2026-12-20T19:30:00.")


def find_movie(conn, movie_id):
    row = conn.execute(
        text(f"SELECT {MOVIE_COLUMNS} FROM movies WHERE id = :id"), {"id": movie_id}
    ).first()
    if row is None:
        abort(404, "Movie not found.")
    return row


def find_screening(conn, screening_id):
    row = conn.execute(
        text(SCREENING_QUERY + " WHERE s.id = :id"), {"id": screening_id}
    ).first()
    if row is None:
        abort(404, "Screening not found.")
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


@app.get("/movies")
def list_movies():
    with engine.connect() as conn:
        rows = conn.execute(text(f"SELECT {MOVIE_COLUMNS} FROM movies ORDER BY id"))
        return jsonify([movie_to_dict(row) for row in rows])


@app.get("/movies/<int:movie_id>")
def get_movie(movie_id):
    with engine.connect() as conn:
        return jsonify(movie_to_dict(find_movie(conn, movie_id)))


@app.get("/movies/<int:movie_id>/screenings")
def movie_screenings(movie_id):
    with engine.connect() as conn:
        find_movie(conn, movie_id)
        rows = conn.execute(
            text(SCREENING_QUERY + " WHERE s.movie_id = :id ORDER BY s.starts_at"),
            {"id": movie_id},
        )
        return jsonify([screening_to_dict(row) for row in rows])


@app.post("/movies")
@require_token
def add_movie():
    data = read_body("title", "duration_min")
    params = {
        "title": data["title"],
        "genre": data.get("genre"),
        "duration_min": read_int(data, "duration_min"),
        "description": data.get("description"),
    }
    with engine.begin() as conn:
        row = conn.execute(
            text(
                "INSERT INTO movies (title, genre, duration_min, description) "
                "VALUES (:title, :genre, :duration_min, :description) "
                f"RETURNING {MOVIE_COLUMNS}"
            ),
            params,
        ).first()
    return jsonify(movie_to_dict(row)), 201


@app.put("/movies/<int:movie_id>")
@require_token
def update_movie(movie_id):
    data = read_body("title", "duration_min")
    params = {
        "id": movie_id,
        "title": data["title"],
        "genre": data.get("genre"),
        "duration_min": read_int(data, "duration_min"),
        "description": data.get("description"),
    }
    with engine.begin() as conn:
        row = conn.execute(
            text(
                "UPDATE movies SET title = :title, genre = :genre, "
                "duration_min = :duration_min, description = :description "
                f"WHERE id = :id RETURNING {MOVIE_COLUMNS}"
            ),
            params,
        ).first()
    if row is None:
        abort(404, "Movie not found.")
    return jsonify(movie_to_dict(row))


@app.delete("/movies/<int:movie_id>")
@require_token
def delete_movie(movie_id):
    with engine.begin() as conn:
        deleted = conn.execute(
            text("DELETE FROM movies WHERE id = :id"), {"id": movie_id}
        ).rowcount
    if deleted == 0:
        abort(404, "Movie not found.")
    return "", 204


@app.get("/screenings")
def list_screenings():
    with engine.connect() as conn:
        rows = conn.execute(text(SCREENING_QUERY + " ORDER BY s.starts_at"))
        return jsonify([screening_to_dict(row) for row in rows])


@app.get("/screenings/<int:screening_id>")
def get_screening(screening_id):
    with engine.connect() as conn:
        return jsonify(screening_to_dict(find_screening(conn, screening_id)))


@app.post("/screenings")
@require_token
def add_screening():
    data = read_body("movie_id", "hall_id", "starts_at")
    params = {
        "movie_id": read_int(data, "movie_id"),
        "hall_id": read_int(data, "hall_id"),
        "starts_at": read_time(data),
        "price": read_price(data),
    }
    with engine.begin() as conn:
        find_movie(conn, params["movie_id"])
        new_id = conn.execute(
            text(
                "INSERT INTO screenings (movie_id, hall_id, starts_at, price) "
                "VALUES (:movie_id, :hall_id, :starts_at, :price) RETURNING id"
            ),
            params,
        ).scalar_one()
        row = find_screening(conn, new_id)
    return jsonify(screening_to_dict(row)), 201


@app.put("/screenings/<int:screening_id>")
@require_token
def update_screening(screening_id):
    data = read_body("hall_id", "starts_at")
    params = {
        "id": screening_id,
        "hall_id": read_int(data, "hall_id"),
        "starts_at": read_time(data),
        "price": read_price(data),
    }
    with engine.begin() as conn:
        updated = conn.execute(
            text(
                "UPDATE screenings SET hall_id = :hall_id, starts_at = :starts_at, "
                "price = :price WHERE id = :id"
            ),
            params,
        ).rowcount
        if updated == 0:
            abort(404, "Screening not found.")
        row = find_screening(conn, screening_id)
    return jsonify(screening_to_dict(row))


@app.delete("/screenings/<int:screening_id>")
@require_token
def delete_screening(screening_id):
    with engine.begin() as conn:
        deleted = conn.execute(
            text("DELETE FROM screenings WHERE id = :id"), {"id": screening_id}
        ).rowcount
    if deleted == 0:
        abort(404, "Screening not found.")
    return "", 204
