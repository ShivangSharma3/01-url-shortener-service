# URL Shortener

Open the [browser interface](http://127.0.0.1:8000/ui/) after starting the server. HTML, CSS and JavaScript live in `frontend/`. The browser saves links and management tokens in local storage for this origin.

A FastAPI service that creates short links, redirects visitors, and tracks how many redirects the server issued. Links can have custom aliases and expiration dates. A per-link management token protects statistics and deletion.

## Run locally

Use Python 3.11+ and SQLite 3.35+ or run the PostgreSQL and Redis stack with Docker Compose.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn core.main:app --reload
```

SQLite creates `links.db` in the working directory. Links survive application restarts. Open [Swagger UI](http://127.0.0.1:8000/docs) to explore the API.

For the PostgreSQL and Redis stack, use `docker compose up --build`. Compose stores database data in a named volume and binds the API to localhost. Its credentials are for local development. Set `DATABASE_URL` to a SQLAlchemy PostgreSQL URL such as `postgresql+psycopg://user:password@host:5432/db` to use another database. Set `REDIS_URL` to enable caching. Set a distinct `CACHE_NAMESPACE` for each database sharing a Redis server.

## Try the API

```bash
curl -sS http://127.0.0.1:8000/shorten \
  -H 'Content-Type: application/json' \
  -d '{"url":"https://example.com/articles/fastapi","alias":"fastapi-demo","expires_in_seconds":3600}'

curl -i http://127.0.0.1:8000/fastapi-demo
```

Creation returns the short URL and a `management_token`. Save that token privately. It is returned once. Set `TOKEN` to the returned value before using the management endpoints.

```bash
curl -sS -H "Authorization: Bearer $TOKEN" http://127.0.0.1:8000/links/fastapi-demo/stats
curl -i -X DELETE -H "Authorization: Bearer $TOKEN" http://127.0.0.1:8000/links/fastapi-demo
```

| Method and path | Behavior |
| --- | --- |
| `POST /shorten` | Creates a link and returns 201. Optional aliases accept 3–32 ASCII letters, digits, underscores or hyphens. Optional expiration accepts 1–31,536,000 seconds. |
| `GET /{short_code}` | Returns 302 with a `Location` header and counts one redirect. |
| `GET /links/{code}/stats` | Requires the management token and returns timestamps and redirect count. |
| `DELETE /links/{code}` | Requires the management token and returns 204. |
| `GET /health` | Returns an application liveness response. |

Unknown, expired and deleted links return 404. Invalid input returns 422. An occupied or reserved alias returns 409. Timestamps are seconds since the Unix epoch.

## Project structure

| Path | Responsibility |
| --- | --- |
| `core/main.py` | Uvicorn entry point |
| `url_shortener/api.py` | Application lifecycle, routes, database transactions and Redis access |
| `url_shortener/database.py` | SQL table and active-link query conditions |
| `url_shortener/schemas.py` | URL, alias and expiration validation |
| `url_shortener/codes.py` | Short code generation and reserved names |
| `url_shortener/auth.py` | Management token checks |
| `tests/unit/` | Code and input rules |
| `tests/integration/` | HTTP flows with isolated databases |
| `benchmarks/redirects.py` | Concurrent HTTP redirect benchmark |

## Design

```mermaid
flowchart LR
    Client --> API["FastAPI"]
    API --> DB["SQLite or PostgreSQL"]
    API -. optional destination cache .-> Redis
    API -->|302 Location| Client
```

The database primary key enforces uniqueness. A generated six-character code uses the 62-character letter-and-digit alphabet, with bounded retries when codes collide. The database checks link activity and increments the redirect count atomically. Redis optionally caches destinations for 60 seconds and the API falls back to the database on cache errors. Cache hits still write to the database for exact redirect counts and to enforce expiration and deletion. Counts represent redirect responses issued by the service, which can include bots and repeat requests.

## Tests and benchmark

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
python -m benchmarks.redirects --requests 1000 --workers 8
```

Run the benchmark against a running instance. It creates one link, warms it up, then reports throughput, p50 and p95 latency and HTTP status counts without following redirects. Keep the database, workload and hardware fixed when comparing Redis settings.

The project is intended for local learning. A public deployment would need abuse controls, HTTPS, trusted host configuration, managed schema migrations and operational monitoring.
