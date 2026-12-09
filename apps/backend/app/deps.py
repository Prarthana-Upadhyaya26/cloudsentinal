import secrets
from collections.abc import Iterator

from fastapi import Depends, Header, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import db
from .config import settings
from .models import ApiKey, Repository
from .security import hash_key


def get_db() -> Iterator[Session]:
    with db.SessionLocal() as session:
        yield session


def require_admin(x_admin_token: str | None = Header(default=None)) -> None:
    if not settings.admin_token:
        raise HTTPException(503, "admin endpoints are disabled (CS_ADMIN_TOKEN not set)")
    if not x_admin_token or not secrets.compare_digest(x_admin_token, settings.admin_token):
        raise HTTPException(401, "invalid admin token")


def require_repo(
    x_api_key: str | None = Header(default=None), session: Session = Depends(get_db)
) -> Repository:
    if not x_api_key:
        raise HTTPException(401, "missing X-API-Key")
    row = session.scalar(
        select(ApiKey).where(ApiKey.key_hash == hash_key(x_api_key), ApiKey.revoked_at.is_(None))
    )
    if row is None:
        raise HTTPException(401, "invalid API key")
    return row.repo
