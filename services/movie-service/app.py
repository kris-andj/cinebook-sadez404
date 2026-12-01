import os

from flask import Flask, jsonify
from sqlalchemy import create_engine, text

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+psycopg://cinebook:cinebook-dev@localhost:5432/moviedb",
)
engine = create_engine(DATABASE_URL, pool_pre_ping=True)

app = Flask(__name__)

SERVICE_NAME = "movie-service"
OWNER = "Kristina"


def not_implemented():
    return jsonify({"error": "not implemented yet", "owner": OWNER}), 501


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


# TODO(Kristina): list movies from Movie DB
@app.get("/movies")
def list_movies():
    return not_implemented()


# TODO(Kristina): movie details
@app.get("/movies/<int:movie_id>")
def get_movie(movie_id):
    return not_implemented()


# TODO(Kristina): add a movie
@app.post("/movies")
def add_movie():
    return not_implemented()


# TODO(Kristina): update a movie
@app.put("/movies/<int:movie_id>")
def update_movie(movie_id):
    return not_implemented()


# TODO(Kristina): delete a movie
@app.delete("/movies/<int:movie_id>")
def delete_movie(movie_id):
    return not_implemented()


# TODO(Kristina): screening details
@app.get("/screenings/<int:screening_id>")
def get_screening(screening_id):
    return not_implemented()


# TODO(Kristina): add a screening
@app.post("/screenings")
def add_screening():
    return not_implemented()
