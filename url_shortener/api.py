import os
import re
import secrets
import time
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import FastAPI, Header, HTTPException, Request, Response
from fastapi.responses import RedirectResponse
from redis import Redis
from redis.exceptions import RedisError
from sqlalchemy import create_engine, insert, select, update
from sqlalchemy.exc import IntegrityError

from .auth import authorize, token_hash
from .codes import RESERVED_CODES, generate_short_code
from .database import active_link, links, metadata
from .schemas import URLRequest

NO_CACHE = {"Cache-Control": "no-store"}


def create_app(database_url: str | None = None, redis_url: str | None = None) -> FastAPI:
    database_url = database_url or os.getenv("DATABASE_URL", "sqlite:///./links.db")
    redis_url = redis_url if redis_url is not None else os.getenv("REDIS_URL")
    engine = create_engine(database_url, pool_pre_ping=True)
    cache = (
        Redis.from_url(redis_url, decode_responses=True, socket_timeout=0.2,
                       socket_connect_timeout=0.2)
        if redis_url else None
    )

    def cache_key(code: str) -> str:
        namespace = os.getenv("CACHE_NAMESPACE", "url-shortener")
        return f"{namespace}:destination:{code}"

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        metadata.create_all(engine)
        try:
            yield
        finally:
            if cache is not None:
                cache.close()
            engine.dispose()

    app = FastAPI(title="URL Shortener", lifespan=lifespan)

    @app.get("/")
    def home():
        return {"message": "URL Shortener is running"}

    @app.get("/health")
    def health_check():
        return {"status": "healthy", "service": "url-shortener"}

    @app.post("/shorten", status_code=201)
    def shorten_url(payload: URLRequest, request: Request, response: Response):
        response.headers.update(NO_CACHE)
        if payload.alias and payload.alias.lower() in RESERVED_CODES:
            raise HTTPException(409, "Alias is reserved")

        now = int(time.time())
        expires_at = now + payload.expires_in_seconds if payload.expires_in_seconds else None
        token = secrets.token_urlsafe(32)
        destination = str(payload.url)

        for _ in range(10):
            code = payload.alias or generate_short_code()
            if code.lower() in RESERVED_CODES:
                continue
            try:
                with engine.begin() as db:
                    db.execute(insert(links).values(
                        code=code, url=destination, created_at=now, expires_at=expires_at,
                        token_hash=token_hash(token)
                    ))
            except IntegrityError:
                with engine.connect() as db:
                    collision = db.scalar(select(links.c.code).where(links.c.code == code))
                if collision is None:
                    raise
                if payload.alias:
                    raise HTTPException(409, "Alias already exists") from None
                continue

            return {
                "original_url": destination,
                "short_code": code,
                "short_url": str(request.url_for("redirect_to_original", short_code=code)),
                "expires_at": expires_at,
                "management_token": token,
            }
        raise HTTPException(503, "Could not allocate a short code")

    @app.get("/links/{code}/stats")
    def link_stats(code: str, authorization: Annotated[str | None, Header()] = None):
        with engine.connect() as db:
            entry = authorize(db, code, int(time.time()), authorization)
            return {
                "short_code": code,
                "original_url": entry["url"],
                "clicks": entry["clicks"],
                "created_at": entry["created_at"],
                "expires_at": entry["expires_at"],
            }

    @app.delete("/links/{code}", status_code=204)
    def delete_link(code: str, authorization: Annotated[str | None, Header()] = None):
        now = int(time.time())
        with engine.begin() as db:
            authorize(db, code, now, authorization)
            db.execute(update(links).where(active_link(code, now)).values(deleted_at=now))
        if cache is not None:
            try:
                cache.delete(cache_key(code))
            except RedisError:
                pass

    @app.get("/{short_code}")
    def redirect_to_original(short_code: str):
        if not re.fullmatch(r"[a-zA-Z0-9_-]{3,32}", short_code):
            raise HTTPException(404, "Short URL not found")

        destination = None
        if cache is not None:
            try:
                destination = cache.get(cache_key(short_code))
            except RedisError:
                pass

        # The database remains authoritative for expiry, deletion and click counts.
        returning_column = links.c.code if destination is not None else links.c.url
        with engine.begin() as db:
            result = db.scalar(
                update(links)
                .where(active_link(short_code, int(time.time())))
                .values(clicks=links.c.clicks + 1)
                .returning(returning_column)
            )
        if result is None:
            raise HTTPException(404, "Short URL not found", headers=NO_CACHE)

        if destination is None:
            destination = result
            if cache is not None:
                try:
                    cache.set(cache_key(short_code), destination, ex=60)
                except RedisError:
                    pass
        return RedirectResponse(destination, status_code=302, headers=NO_CACHE)

    return app
