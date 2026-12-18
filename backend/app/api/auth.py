from datetime import timedelta

from fastapi import APIRouter, HTTPException, Request, Response
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..config import Settings
from ..deps import Config, CurrentUser, Db, Writer, audit, client_ip
from ..models import ApiToken, User, UserSession, utcnow
from ..ratelimit import limiter
from ..schemas import Credentials, Login, SessionOut, TokenCreate, TokenCreated, TokenOut, UserOut
from ..security import TOKEN_PREFIX, csrf_token, hash_password, hash_token, new_token, verify_password

router = APIRouter(prefix="/auth", tags=["Authentication"])
_WINDOW = 15 * 60
_MAX_TOKENS = 20


def _limit(request: Request, settings: Settings, email: str) -> None:
    """Counts per address and per account, so neither one attacker nor one target gets unlimited tries."""
    limit = settings.login_attempts_per_15_minutes
    limiter.hit(f"auth-ip:{client_ip(request, settings)}", limit * 3, _WINDOW)
    limiter.hit(f"auth-email:{email}", limit, _WINDOW)


def _start_session(db: Session, response: Response, settings: Settings, user: User) -> SessionOut:
    db.execute(delete(UserSession).where(UserSession.expires_at <= utcnow()))
    token = new_token()
    lifetime = timedelta(hours=settings.session_hours)
    db.add(UserSession(token_hash=hash_token(token), user_id=user.id, expires_at=utcnow() + lifetime))
    db.commit()
    response.set_cookie(
        settings.cookie_name,
        token,
        max_age=int(lifetime.total_seconds()),
        path="/",
        secure=settings.cookie_secure,
        httponly=True,
        samesite="strict",
    )
    return SessionOut(user=UserOut.model_validate(user), csrf_token=csrf_token(token))


@router.post("/register", status_code=201)
def register(body: Credentials, request: Request, response: Response, db: Db, settings: Config) -> SessionOut:
    """Creates a member account and signs in."""
    if not settings.allow_registration:
        raise HTTPException(403, "Registration is closed. Ask an administrator.")
    _limit(request, settings, body.email)
    user = User(email=body.email, password_hash=hash_password(body.password))
    db.add(user)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "This email address cannot be registered. Try signing in.") from None
    audit(db, request, settings, "user.register", user, user.id)
    return _start_session(db, response, settings, user)


@router.post("/login")
def login(body: Login, request: Request, response: Response, db: Db, settings: Config) -> SessionOut:
    _limit(request, settings, body.email)
    user = db.scalar(select(User).where(User.email == body.email))
    valid = verify_password(body.password, user.password_hash if user else None)
    if user is None or not valid or not user.is_active:
        audit(db, request, settings, "user.login_failed", user)
        db.commit()
        raise HTTPException(401, "Wrong email address or password.")
    audit(db, request, settings, "user.login", user, user.id)
    return _start_session(db, response, settings, user)


@router.post("/logout", status_code=204)
def logout(request: Request, response: Response, user: CurrentUser, db: Db, settings: Config) -> None:
    if token := request.cookies.get(settings.cookie_name):
        db.execute(delete(UserSession).where(UserSession.token_hash == hash_token(token)))
    audit(db, request, settings, "user.logout", user, user.id)
    db.commit()
    response.delete_cookie(
        settings.cookie_name, path="/", secure=settings.cookie_secure, httponly=True, samesite="strict"
    )


@router.get("/me")
def me(request: Request, user: CurrentUser, settings: Config) -> SessionOut:
    token = request.cookies.get(settings.cookie_name)
    return SessionOut(user=UserOut.model_validate(user), csrf_token=csrf_token(token) if token else "")


@router.get("/tokens")
def list_tokens(user: CurrentUser, db: Db) -> list[TokenOut]:
    rows = db.scalars(
        select(ApiToken).where(ApiToken.user_id == user.id).order_by(ApiToken.created_at.desc())
    )
    return [TokenOut.model_validate(row) for row in rows]


@router.post("/tokens", status_code=201)
def create_token(body: TokenCreate, request: Request, user: Writer, db: Db, settings: Config) -> TokenCreated:
    """Creates an API token for scripts and CI. The token is shown only in this response."""
    count = db.scalar(select(func.count()).select_from(ApiToken).where(ApiToken.user_id == user.id)) or 0
    if count >= _MAX_TOKENS:
        raise HTTPException(409, f"You can have up to {_MAX_TOKENS} tokens. Delete one first.")
    token = new_token(TOKEN_PREFIX)
    record = ApiToken(user_id=user.id, name=body.name, token_hash=hash_token(token))
    db.add(record)
    db.flush()
    audit(db, request, settings, "token.create", user, record.id)
    db.commit()
    return TokenCreated(
        id=record.id, name=record.name, created_at=record.created_at, last_used_at=None, token=token
    )


@router.delete("/tokens/{token_id}", status_code=204)
def delete_token(token_id: str, request: Request, user: CurrentUser, db: Db, settings: Config) -> None:
    record = db.get(ApiToken, token_id)
    if record is None or record.user_id != user.id:
        raise HTTPException(404, "Token not found.")
    db.delete(record)
    audit(db, request, settings, "token.delete", user, token_id)
    db.commit()
