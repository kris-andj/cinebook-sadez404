import os
import re
from datetime import date, datetime, timedelta

import pika
from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from sqlalchemy import create_engine, text

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+psycopg://cinebook:cinebook-dev@localhost:5432/logdb",
)
RABBITMQ_URL = os.getenv("RABBITMQ_URL", "amqp://guest:guest@rabbitmq:5672/%2F")
EXCHANGE = os.getenv("LOG_EXCHANGE", "cinebook-logs")
QUEUE = os.getenv("LOG_QUEUE", "logs")
ROUTING_KEY = "logs"

engine = create_engine(DATABASE_URL, pool_pre_ping=True)

app = FastAPI(title="CineBook log-service", version="0.1.0")

SERVICE_NAME = "log-service"
OWNER = "Bor"

LOG_COLUMNS = "id, line, logged_at, level, url, correlation_id, service, message, created_at"

# <timestamp> <LogType> <URL> Correlation: <id> [<service>] - <message>
LOG_PATTERN = re.compile(
    r"^(?P<timestamp>\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2},\d{3}) "
    r"(?P<level>[A-Z]+) (?P<url>\S+) Correlation: (?P<correlation_id>\S+) "
    r"\[(?P<service>[^\]]+)\] - (?P<message>.*)$"
)


def parse_log_line(line: str) -> dict:
    match = LOG_PATTERN.match(line)
    if match is None:
        return {
            "line": line,
            "logged_at": None,
            "level": None,
            "url": None,
            "correlation_id": None,
            "service": None,
            "message": line,
        }
    parsed = match.groupdict()
    parsed["logged_at"] = datetime.strptime(
        parsed.pop("timestamp"), "%Y-%m-%d %H:%M:%S,%f"
    )
    parsed["line"] = line
    return parsed


def log_to_dict(row) -> dict:
    return {
        "id": row.id,
        "line": row.line,
        "logged_at": row.logged_at.isoformat() if row.logged_at else None,
        "level": row.level,
        "url": row.url,
        "correlation_id": row.correlation_id,
        "service": row.service,
        "message": row.message,
        "created_at": row.created_at.isoformat(),
    }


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


@app.post("/logs")
def fetch_logs():
    try:
        connection = pika.BlockingConnection(pika.URLParameters(RABBITMQ_URL))
    except Exception:
        raise HTTPException(status_code=503, detail="RabbitMQ is not reachable.")
    try:
        channel = connection.channel()
        channel.exchange_declare(exchange=EXCHANGE, exchange_type="direct", durable=True)
        channel.queue_declare(queue=QUEUE, durable=True)
        channel.queue_bind(queue=QUEUE, exchange=EXCHANGE, routing_key=ROUTING_KEY)
        stored = 0
        while True:
            method, _properties, body = channel.basic_get(queue=QUEUE, auto_ack=False)
            if method is None:
                break
            parsed = parse_log_line(body.decode("utf-8"))
            with engine.begin() as conn:
                conn.execute(
                    text(
                        "INSERT INTO logs (line, logged_at, level, url, correlation_id, service, message) "
                        "VALUES (:line, :logged_at, :level, :url, :correlation_id, :service, :message)"
                    ),
                    parsed,
                )
            channel.basic_ack(delivery_tag=method.delivery_tag)
            stored += 1
    finally:
        connection.close()
    return {"fetched": stored}


@app.get("/logs/{datumOd}/{datumDo}")
def get_logs(datumOd: date, datumDo: date):
    if datumDo < datumOd:
        raise HTTPException(
            status_code=400, detail="datumDo must not be earlier than datumOd."
        )
    with engine.connect() as conn:
        rows = conn.execute(
            text(
                f"SELECT {LOG_COLUMNS} FROM logs "
                "WHERE created_at >= :datum_od AND created_at < :datum_do "
                "ORDER BY created_at, id"
            ),
            {"datum_od": datumOd, "datum_do": datumDo + timedelta(days=1)},
        ).all()
    return [log_to_dict(row) for row in rows]


@app.delete("/logs")
def delete_logs():
    with engine.begin() as conn:
        deleted = conn.execute(text("DELETE FROM logs")).rowcount
    return {"deleted": deleted}
