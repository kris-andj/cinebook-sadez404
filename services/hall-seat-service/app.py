import os

from flask import Flask, jsonify
from sqlalchemy import create_engine, text

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+psycopg://cinebook:cinebook-dev@localhost:5432/halldb",
)
engine = create_engine(DATABASE_URL, pool_pre_ping=True)

app = Flask(__name__)

SERVICE_NAME = "hall-seat-service"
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


# TODO(Kristina): list halls from Hall DB
@app.get("/halls")
def list_halls():
    return not_implemented()


# TODO(Kristina): update a hall
@app.put("/halls/<int:hall_id>")
def update_hall(hall_id):
    return not_implemented()


# TODO(Kristina): delete a hall
@app.delete("/halls/<int:hall_id>")
def delete_hall(hall_id):
    return not_implemented()


# TODO(Kristina): free/occupied seats for a screening
@app.get("/screenings/<int:screening_id>/seats")
def screening_seats(screening_id):
    return not_implemented()


# TODO(Kristina): temporarily lock seats (locked_until)
@app.post("/seats/lock")
def lock_seats():
    return not_implemented()


# TODO(Kristina): release locked seats
@app.post("/seats/release")
def release_seats():
    return not_implemented()
