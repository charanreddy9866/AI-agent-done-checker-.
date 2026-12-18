import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import TypeAdapter
from sqlalchemy import select, text
from sqlalchemy.exc import InterfaceError, OperationalError
from sqlalchemy.orm import Session

from .api import auth, overview, tasks
from .config import Settings, get_settings
from .db import get_engine
from .deps import Db
from .logs import configure_logging
from .middleware import BodyLimit, RequestContext
from .models import User
from .schemas import Credentials
from .security import hash_password
from .static_site import BASE_POLICY, mount_site

logger = logging.getLogger(__name__)
API = "/api/v1"
_DOCS_POLICY = BASE_POLICY.replace("'unsafe-inline'", "'unsafe-inline' https://cdn.jsdelivr.net").replace(
    "img-src 'self' data:", "img-src 'self' data: https://fastapi.tiangolo.com"
)


def create_first_admin(settings: Settings) -> None:
    """Creates the administrator from the environment once. Later changes to the variables do nothing."""
    if not settings.bootstrap_admin_email or not settings.bootstrap_admin_password:
        return
    account = TypeAdapter(Credentials).validate_python(
        {
            "email": settings.bootstrap_admin_email,
            "password": settings.bootstrap_admin_password.get_secret_value(),
        }
    )
    with Session(get_engine()) as db:
        if db.scalar(select(User.id).where(User.email == account.email)) is None:
            db.add(User(email=account.email, password_hash=hash_password(account.password), role="admin"))
            db.commit()
            logger.info("administrator created")


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    configure_logging(settings.log_level)
    try:
        create_first_admin(settings)
    except (OperationalError, InterfaceError):
        # Keep serving, so that /health/ready can report the problem and recover later.
        logger.error("database not reachable at startup")
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="AI Agent Done Checker",
        version="1.0.0",
        description="Checks an AI agent's completion claim against evidence.",
        openapi_url="/api/openapi.json",
        docs_url=None,
        redoc_url=None,
        lifespan=lifespan,
    )

    @app.exception_handler(RequestValidationError)
    def invalid(_request: Request, error: RequestValidationError) -> JSONResponse:
        # The default answer repeats the input, which could be a password.
        details = [{"loc": e["loc"], "msg": e["msg"], "type": e["type"]} for e in error.errors()]
        return JSONResponse({"detail": details}, 422)

    @app.exception_handler(OperationalError)
    @app.exception_handler(InterfaceError)
    def database_down(_request: Request, error: Exception) -> JSONResponse:
        logger.error("database error: %s", type(error).__name__)
        return JSONResponse({"detail": "The database is not available. Try again later."}, 503)

    @app.exception_handler(Exception)
    def unexpected(_request: Request, _error: Exception) -> JSONResponse:
        return JSONResponse({"detail": "Something went wrong on the server."}, 500)

    @app.get("/health", tags=["Health"])
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/health/ready", tags=["Health"])
    def ready(db: Db) -> dict[str, str]:
        """Also checks the database."""
        db.execute(text("SELECT 1 FROM users LIMIT 1"))
        return {"status": "ok", "database": "ok"}

    @app.get("/api/docs", include_in_schema=False)
    def docs() -> HTMLResponse:
        page = get_swagger_ui_html(openapi_url="/api/openapi.json", title="API documentation")
        policy = f"{_DOCS_POLICY}; script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net"
        page.headers["Content-Security-Policy"] = policy
        return page

    app.include_router(auth.router, prefix=API)
    app.include_router(tasks.router, prefix=API)
    app.include_router(overview.router, prefix=API)
    if settings.static_dir is not None:
        mount_site(app, settings.static_dir)

    # Room for JSON escaping and multipart headers around the largest allowed upload.
    app.add_middleware(BodyLimit, max_bytes=settings.max_upload_bytes * 2 + 100_000)
    if settings.allowed_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.allowed_origins,
            allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
            allow_headers=["Authorization", "Content-Type"],
        )
    app.add_middleware(RequestContext, secure=settings.cookie_secure)
    return app


app = create_app()
