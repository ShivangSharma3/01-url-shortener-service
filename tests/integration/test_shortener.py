from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient
from redis.exceptions import ConnectionError

from url_shortener import api


@pytest.fixture
def database_url(tmp_path):
    return f"sqlite:///{tmp_path / 'test.db'}"


@pytest.fixture
def client(database_url):
    with TestClient(api.create_app(database_url, ""), follow_redirects=False) as client:
        yield client


def create_link(client, **fields):
    response = client.post("/shorten", json={"url": "https://example.com/path", **fields})
    assert response.status_code == 201, response.text
    return response.json()


def test_redirect_stats_and_delete(client):
    link = create_link(client)
    code = link["short_code"]
    assert len(code) == 6
    assert link["short_url"].endswith(f"/{code}")
    response = client.get(f"/{code}")
    assert response.status_code == 302
    assert response.headers["location"] == "https://example.com/path"
    assert response.headers["cache-control"] == "no-store"
    stats_path = f"/links/{code}/stats"
    auth = {"Authorization": f"Bearer {link['management_token']}"}
    assert client.get(stats_path).status_code == 401
    assert client.get(stats_path, headers={"Authorization": "Bearer wrong"}).status_code == 403
    assert client.get(stats_path, headers=auth).json()["clicks"] == 1
    assert client.delete(f"/links/{code}", headers=auth).status_code == 204
    assert client.get(f"/{code}").status_code == 404


def test_validates_input_and_reserves_aliases(client):
    assert client.get("/health").status_code == 200
    assert client.get("/unknown").status_code == 404
    assert client.post("/shorten", json={"url": "invalid"}).status_code == 422
    assert client.post("/shorten", json={"url": "https://example.com", "alias": "health"}).status_code == 409
    body = {"url": "https://example.com", "alias": "demo-link"}
    assert client.post("/shorten", json=body).status_code == 201
    assert client.post("/shorten", json=body).status_code == 409


def test_generated_collision_retries(client, monkeypatch):
    create_link(client, alias="abc123")
    candidates = iter(["abc123", "def456"])
    monkeypatch.setattr(api, "generate_short_code", lambda: next(candidates))
    assert create_link(client)["short_code"] == "def456"


def test_expiration_at_deadline(client, monkeypatch):
    monkeypatch.setattr(api, "time", type("Clock", (), {"time": staticmethod(lambda: 100)}))
    create_link(client, alias="expires", expires_in_seconds=1)
    assert client.get("/expires").status_code == 302
    monkeypatch.setattr(api.time, "time", lambda: 101)
    assert client.get("/expires").status_code == 404


def test_database_survives_application_restart(database_url):
    with TestClient(api.create_app(database_url, "")) as first:
        create_link(first, alias="persistent")
    with TestClient(api.create_app(database_url, ""), follow_redirects=False) as second:
        assert second.get("/persistent").status_code == 302


def test_concurrent_clicks_are_counted(client):
    link = create_link(client, alias="popular")
    with ThreadPoolExecutor(max_workers=8) as pool:
        statuses = list(pool.map(lambda _: client.get("/popular").status_code, range(32)))
    assert statuses == [302] * 32
    response = client.get(
        "/links/popular/stats",
        headers={"Authorization": f"Bearer {link['management_token']}"},
    )
    assert response.json()["clicks"] == 32


def test_redis_hit_and_failure(database_url, monkeypatch):
    class Cache:
        value = None
        unavailable = False

        def get(self, key):
            if self.unavailable:
                raise ConnectionError("simulated outage")
            return self.value

        def set(self, key, value, ex):
            assert ex == 60
            self.value = value

        def delete(self, key):
            raise ConnectionError("simulated outage during deletion")

        def close(self):
            pass

    cache = Cache()
    monkeypatch.setattr(api.Redis, "from_url", lambda *args, **kwargs: cache)

    with TestClient(api.create_app(database_url, "redis://unused"), follow_redirects=False) as client:
        link = create_link(client, alias="cached")
        assert client.get("/cached").status_code == 302
        assert cache.value == "https://example.com/path"
        assert client.get("/cached").headers["location"] == cache.value
        cache.unavailable = True
        assert client.get("/cached").status_code == 302
        auth = {"Authorization": f"Bearer {link['management_token']}"}
        assert client.delete("/links/cached", headers=auth).status_code == 204
        cache.unavailable = False
        assert cache.value is not None
        assert client.get("/cached").status_code == 404
