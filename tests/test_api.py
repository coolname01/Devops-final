import pytest
from fastapi.testclient import TestClient

from app.main import app, storage


@pytest.fixture
def client():
    storage.clear()
    with TestClient(app) as c:
        yield c


def test_health(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_create_and_list_items(client):
    assert client.get("/items").json() == []

    resp = client.post("/items", json={"title": "write report"})
    assert resp.status_code == 201
    created = resp.json()
    assert created == {"id": 1, "title": "write report", "done": False}

    client.post("/items", json={"title": "build image", "done": True})
    items = client.get("/items").json()
    assert [i["title"] for i in items] == ["write report", "build image"]
    assert items[1]["done"] is True


def test_list_items_pagination(client):
    for n in range(5):
        client.post("/items", json={"title": f"task {n}"})
    page = client.get("/items", params={"limit": 2, "offset": 1}).json()
    assert [i["id"] for i in page] == [2, 3]
    assert client.get("/items", params={"limit": 0}).status_code == 422


def test_metrics_exposed(client):
    client.get("/health")
    client.post("/items", json={})
    resp = client.get("/metrics")
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("text/plain")
    body = resp.text
    assert 'http_requests_total{method="GET",path="/health",status="200"}' in body
    assert "http_request_duration_seconds_bucket" in body
    assert 'http_errors_total{method="POST",path="/items",status="422"}' in body


@pytest.mark.parametrize(
    "payload",
    [{}, {"title": ""}, {"title": "x" * 201}, {"title": "ok", "done": "maybe"}],
)
def test_create_item_invalid_payload(client, payload):
    resp = client.post("/items", json=payload)
    assert resp.status_code == 422


def test_unknown_route_returns_404(client):
    resp = client.get("/does-not-exist")
    assert resp.status_code == 404


def test_method_not_allowed(client):
    resp = client.delete("/health")
    assert resp.status_code == 405
