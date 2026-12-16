"""Todo REST-сервис с метриками Prometheus.

Конфигурация задаётся только переменными окружения:
APP_HOST, APP_PORT, APP_VERSION, LOG_LEVEL.
"""

from __future__ import annotations

import logging
import os
import time
from itertools import count, islice
from threading import Lock
from typing import Annotated

from fastapi import FastAPI, Query, Request, Response
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    CollectorRegistry,
    Counter,
    Gauge,
    Histogram,
    generate_latest,
)
from pydantic import BaseModel, Field

APP_VERSION = os.getenv("APP_VERSION", "0.0.0-dev")
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()

logging.basicConfig(level=LOG_LEVEL, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger("todo")

registry = CollectorRegistry()

REQUESTS_TOTAL = Counter(
    "http_requests_total",
    "Total HTTP requests",
    ["method", "path", "status"],
    registry=registry,
)
REQUEST_DURATION = Histogram(
    "http_request_duration_seconds",
    "HTTP request duration in seconds",
    ["method", "path"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0),
    registry=registry,
)
ERRORS_TOTAL = Counter(
    "http_errors_total",
    "Total HTTP responses with status >= 400",
    ["method", "path", "status"],
    registry=registry,
)
APP_INFO = Gauge("app_info", "Application info", ["version"], registry=registry)
APP_INFO.labels(version=APP_VERSION).set(1)
ITEMS_COUNT = Gauge("todo_items", "Number of stored todo items", registry=registry)


class ItemIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    done: bool = False


class Item(ItemIn):
    id: int


class Storage:
    """Потокобезопасное хранилище задач в памяти."""

    def __init__(self) -> None:
        self._items: dict[int, Item] = {}
        self._ids = count(1)
        self._lock = Lock()

    def list(self, limit: int, offset: int = 0) -> list[Item]:
        with self._lock:
            return list(islice(self._items.values(), offset, offset + limit))

    def add(self, data: ItemIn) -> Item:
        with self._lock:
            item = Item(id=next(self._ids), **data.model_dump())
            self._items[item.id] = item
            ITEMS_COUNT.set(len(self._items))
            return item

    def clear(self) -> None:
        with self._lock:
            self._items.clear()
            self._ids = count(1)
            ITEMS_COUNT.set(0)


storage = Storage()

app = FastAPI(title="Todo Service", version=APP_VERSION)


def _route_path(request: Request) -> str:
    # Шаблон маршрута вместо фактического пути, чтобы число временных рядов не росло.
    route = request.scope.get("route")
    return getattr(route, "path", "unmatched")


@app.middleware("http")
async def metrics_middleware(request: Request, call_next):
    start = time.perf_counter()
    status = 500
    try:
        response = await call_next(request)
        status = response.status_code
        return response
    finally:
        path = _route_path(request)
        if path != "/metrics":
            elapsed = time.perf_counter() - start
            REQUESTS_TOTAL.labels(request.method, path, str(status)).inc()
            REQUEST_DURATION.labels(request.method, path).observe(elapsed)
            if status >= 400:
                ERRORS_TOTAL.labels(request.method, path, str(status)).inc()


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/version")
def version() -> dict[str, str]:
    return {"version": APP_VERSION}


@app.get("/items", response_model=list[Item])
def list_items(
    limit: Annotated[int, Query(ge=1, le=1000)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[Item]:
    return storage.list(limit=limit, offset=offset)


@app.post("/items", response_model=Item, status_code=201)
def create_item(data: ItemIn) -> Item:
    item = storage.add(data)
    logger.info("created item id=%s", item.id)
    return item


@app.get("/metrics")
def metrics() -> Response:
    return Response(generate_latest(registry), media_type=CONTENT_TYPE_LATEST)


def run() -> None:
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host=os.getenv("APP_HOST", "0.0.0.0"),  # noqa: S104 — в контейнере нужно слушать все интерфейсы
        port=int(os.getenv("APP_PORT", "8000")),
        log_level=LOG_LEVEL.lower(),
    )


if __name__ == "__main__":
    run()
