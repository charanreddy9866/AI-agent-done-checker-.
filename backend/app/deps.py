"""Authentication, authorization and request helpers shared by the routes."""

import ipaddress
from typing import Annotated

from fastapi import Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from .ai.provider import LLMProvider, build_provider
from .config import Settings, get_settings
from .db import get_db
from .models import ApiToken, AuditEvent, User, UserSession, utcnow
from .ratelimit import limiter
from .security import TOKEN_PREFIX, csrf_token, hash_token, same

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
Db = Annotated[Session, Depends(get_db)]
Config = Annotated[Settings, Depends(get_settings)]


def client_ip(request: Request, settings: Settings) -> str:
    """Trusts X-Forwarded-For only as far as the configured number of proxies, counted from the right."""
    if settings.trusted_proxy_hops:
        # A proxy may add its own header instead of extending the visitor's, so read all of them.
        header = ",".join(request.headers.getlist("x-forwarded-for"))
        forwarded = [p.strip() for p in header.split(",") if p.strip()]
        if len(forwarded) >= settings.trusted_proxy_hops:
            try:
                return str(ipaddress.ip_address(forwarded[-settings.trusted_proxy_hops]))
            except ValueError:
                pass
    return request.client.host if request.client else ""


def _from_bearer(token: str, db: Session) -> User | None:
    if not token.startswith(TOKEN_PREFIX):
        return None
    record = db.scalar(select(ApiToken).where(ApiToken.token_hash == hash_token(token)))
    if record is None:
        return None
    record.last_used_at = utcnow()
    db.commit()
    return record.user


def _from_cookie(request: Request, db: Session, settings: Settings) -> User | None:
    token = request.cookies.get(settings.cookie_name)
    if not token:
        return None
    record = db.get(UserSession, hash_token(token))
    if record is None or record.expires_at <= utcnow():
        return None
    if request.method not in SAFE_METHODS and not same(
        request.headers.get("x-csrf-token", ""), csrf_token(token)
    ):
        raise HTTPException(403, "Missing or wrong CSRF token.")
    return record.user


def current_user(request: Request, db: Db, settings: Config) -> User:
    scheme, _, value = request.headers.get("authorization", "").partition(" ")
    user = (
        _from_bearer(value.strip(), db) if scheme.lower() == "bearer" else _from_cookie(request, db, settings)
    )
    if user is None or not user.is_active:
        raise HTTPException(401, "Sign in first.", {"WWW-Authenticate": "Bearer"})
    if request.method not in SAFE_METHODS:
        limiter.hit(f"write:{user.id}", settings.writes_per_minute, 60)
    return user


CurrentUser = Annotated[User, Depends(current_user)]


def writer(user: CurrentUser) -> User:
    if user.role == "viewer":
        raise HTTPException(403, "Your account can only read.")
    return user


def admin(user: CurrentUser) -> User:
    if user.role != "admin":
        raise HTTPException(403, "Only administrators can do this.")
    return user


Writer = Annotated[User, Depends(writer)]
Admin = Annotated[User, Depends(admin)]


def llm_provider(settings: Config) -> LLMProvider | None:
    return build_provider(settings)


Provider = Annotated[LLMProvider | None, Depends(llm_provider)]


def audit(
    db: Session, request: Request, settings: Settings, action: str, actor: User | None, target: str = ""
) -> None:
    """Adds an audit record to the current transaction, so it is saved together with the change."""
    db.add(
        AuditEvent(
            actor_id=actor.id if actor else None,
            action=action,
            target=target[:64],
            ip=client_ip(request, settings)[:45],
        )
    )
