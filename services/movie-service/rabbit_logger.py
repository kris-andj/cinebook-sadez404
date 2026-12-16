import logging
import os
import time
import uuid
from datetime import datetime

import pika
from flask import g, request

RABBITMQ_URL = os.getenv("RABBITMQ_URL", "amqp://guest:guest@rabbitmq:5672/%2F")
EXCHANGE = os.getenv("LOG_EXCHANGE", "cinebook-logs")
QUEUE = os.getenv("LOG_QUEUE", "logs")
ROUTING_KEY = "logs"
CORRELATION_HEADER = "X-Correlation-ID"
RETRY_AFTER_SECONDS = 10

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


def send_log(level, message):
    line = log_line(level, request.url, g.correlation_id, g.service_name, message)
    console.info(line)
    if not publisher.publish(line):
        console.warning(f"(log ni bil poslan v RabbitMQ) {line}")


def setup_logging(app, service_name):
    @app.before_request
    def start_request():
        g.service_name = service_name
        g.correlation_id = request.headers.get(CORRELATION_HEADER) or uuid.uuid4().hex
        g.started = time.monotonic()

    @app.after_request
    def finish_request(response):
        if request.path in ("/health", "/docs", "/openapi.json"):
            response.headers[CORRELATION_HEADER] = g.correlation_id
            return response
        duration_ms = round((time.monotonic() - g.started) * 1000)
        if response.status_code >= 500:
            level = "ERROR"
        elif response.status_code >= 400:
            level = "WARN"
        else:
            level = "INFO"
        message = (
            f"Klic storitve {request.method} {request.path}"
            f" -> {response.status_code} ({duration_ms} ms)"
        )
        user_id = g.get("user_id")
        if user_id is not None:
            message += f" uporabnik {user_id}"
        send_log(level, message)
        response.headers[CORRELATION_HEADER] = g.correlation_id
        return response