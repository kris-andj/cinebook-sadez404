import logging
import os
import time
import uuid
from contextvars import ContextVar
from datetime import datetime

import pika
from fastapi import FastAPI, Request

RABBITMQ_URL = os.getenv("RABBITMQ_URL", "amqp://guest:guest@rabbitmq:5672/%2F")
EXCHANGE = os.getenv("LOG_EXCHANGE", "cinebook-logs")
QUEUE = os.getenv("LOG_QUEUE", "logs")
ROUTING_KEY = "logs"
CORRELATION_HEADER = "X-Correlation-ID"
RETRY_AFTER_SECONDS = 10

correlation_id_var: ContextVar[str] = ContextVar("correlation_id", default="")

console = logging.getLogger("cinebook")
console.setLevel(logging.INFO)
if not console.handlers:
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(message)s"))
    console.addHandler(handler)


class RabbitPublisher:
    def __init__(self):
        self.connection = None
        self.channel = None
        self.next_try = 0

    def connect(self):
        self.connection = pika.BlockingConnection(pika.URLParameters(RABBITMQ_URL))
        self.channel = self.connection.channel()
        self.channel.exchange_declare(exchange=EXCHANGE, exchange_type="direct", durable=True)
        self.channel.queue_declare(queue=QUEUE, durable=True)
        self.channel.queue_bind(queue=QUEUE, exchange=EXCHANGE, routing_key=ROUTING_KEY)

    def publish(self, line):
        if time.monotonic() < self.next_try:
            return False
        for attempt in range(2):
            try:
                if self.channel is None or self.channel.is_closed:
                    self.connect()
                self.channel.basic_publish(
                    exchange=EXCHANGE,
                    routing_key=ROUTING_KEY,
                    body=line.encode("utf-8"),
                    properties=pika.BasicProperties(
                        content_type="text/plain", delivery_mode=2
                    ),
                )
                return True
            except Exception:
                self.connection = None
                self.channel = None
        self.next_try = time.monotonic() + RETRY_AFTER_SECONDS
        return False


publisher = RabbitPublisher()


def log_line(level, url, correlation_id, service_name, message):
    now = datetime.now()
    timestamp = now.strftime("%Y-%m-%d %H:%M:%S") + f",{now.microsecond // 1000:03d}"
    return f"{timestamp} {level} {url} Correlation: {correlation_id} [{service_name}] - {message}"


def send_log(level, message, url, correlation_id, service_name):
    line = log_line(level, url, correlation_id, service_name, message)
    console.info(line)
    if not publisher.publish(line):
        console.warning(f"(log ni bil poslan v RabbitMQ) {line}")


def setup_logging(app: FastAPI, service_name: str):
    @app.middleware("http")
    async def log_requests(request: Request, call_next):
        correlation_id = request.headers.get(CORRELATION_HEADER) or uuid.uuid4().hex
        correlation_id_var.set(correlation_id)
        request.state.correlation_id = correlation_id
        request.state.service_name = service_name
        started = time.monotonic()
        skip_logging = request.url.path in ("/health", "/docs", "/openapi.json")
        try:
            response = await call_next(request)
        except Exception:
            if not skip_logging:
                duration_ms = round((time.monotonic() - started) * 1000)
                message = (
                    f"Klic storitve {request.method} {request.url.path} "
                    f"-> 500 ({duration_ms} ms)"
                )
                send_log("ERROR", message, str(request.url), correlation_id, service_name)
            raise
        response.headers[CORRELATION_HEADER] = correlation_id
        if skip_logging:
            return response
        duration_ms = round((time.monotonic() - started) * 1000)
        if response.status_code >= 500:
            level = "ERROR"
        elif response.status_code >= 400:
            level = "WARN"
        else:
            level = "INFO"
        message = (
            f"Klic storitve {request.method} {request.url.path} "
            f"-> {response.status_code} ({duration_ms} ms)"
        )
        user_id = getattr(request.state, "user_id", None)
        if user_id is not None:
            message += f" uporabnik {user_id}"
        send_log(level, message, str(request.url), correlation_id, service_name)
        return response
