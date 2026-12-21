import hashlib
import hmac

from fastapi import HTTPException
from sqlalchemy import select

from .database import active_link, links


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def authorize(db, code: str, now: int, authorization: str | None):
    entry = db.execute(select(links).where(active_link(code, now))).mappings().first()
    if entry is None:
        raise HTTPException(404, "Short URL not found")
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Management token required", {"WWW-Authenticate": "Bearer"})
    supplied_hash = token_hash(authorization.removeprefix("Bearer "))
    if not hmac.compare_digest(entry["token_hash"], supplied_hash):
        raise HTTPException(403, "Invalid management token")
    return entry
