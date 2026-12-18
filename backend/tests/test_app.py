import json
import logging
import re
from pathlib import Path

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.config import Settings
from app.db import get_engine
from app.logs import JsonFormatter
from app.main import app
from app.models import Base
from app.static_site import mount_site


def test_migrations_match_the_models() -> None:
    with get_engine().connect() as connection:
        context = MigrationContext.configure(connection, opts={"compare_type": True})
        assert compare_metadata(context, Base.metadata) == []


def test_security_headers() -> None:
    headers = TestClient(app).get("/health").headers
    assert headers["x-content-type-options"] == "nosniff"
    assert headers["x-frame-options"] == "DENY"
    assert "script-src 'self'" in headers["content-security-policy"]
    assert headers["cache-control"] == "no-store"
    assert re.fullmatch(r"[0-9a-f]{32}", headers["x-request-id"])


def test_the_access_log_counts_forwarded_addresses_without_storing_them(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.INFO, logger="app.access"):
        TestClient(app).get("/health", headers={"X-Forwarded-For": "6.6.6.6, 5.5.5.5"})
    line = JsonFormatter().format(caplog.records[-1])
    assert json.loads(line)["forwarded"] == 2
    assert "5.5.5.5" not in line


def test_other_origins_get_no_cors_access() -> None:
    response = TestClient(app).get("/health", headers={"Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in response.headers


@pytest.mark.parametrize(
    "values",
    [
        {"environment": "production", "cookie_secure": False},
        {"environment": "production", "cors_origins": "*"},
        {"llm_provider": "openai_compatible", "llm_model": ""},
    ],
)
def test_unsafe_settings_stop_the_start(values: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        Settings(**{"cookie_secure": True, **values})  # type: ignore[arg-type]


@pytest.mark.parametrize("prefix", ["postgres://", "postgresql://"])
def test_hosting_database_urls_work(prefix: str) -> None:
    assert Settings(database_url=f"{prefix}u:p@h/d").database_url == "postgresql+psycopg://u:p@h/d"


def test_logs_are_json_without_secrets() -> None:
    record = logging.LogRecord("x", logging.INFO, "f", 1, "key %s", ("ghp_" + "c" * 36,), None)
    entry = json.loads(JsonFormatter().format(record))
    assert entry["message"] == "key [hidden]"


def test_the_site_is_served_with_a_strict_policy(tmp_path: Path) -> None:
    root = tmp_path / "site"
    (root / "_next/static").mkdir(parents=True)
    (root / "index.html").write_text("<script>start()</script><script src='/a.js'></script>")
    (root / "tasks.html").write_text("tasks")
    (root / "404.html").write_text("missing")
    (root / "_next/static/a.js").write_text("1")
    (root / "tasks/new/__next.tasks/new").mkdir(parents=True)
    (root / "tasks/new/__next.tasks/new/__PAGE__.txt").write_text("page")
    (tmp_path / "secret.txt").write_text("secret")
    site = FastAPI()
    mount_site(site, root)
    client = TestClient(site)

    home = client.get("/")
    assert "'sha256-" in home.headers["content-security-policy"]
    assert "script-src 'self' 'unsafe-inline'" not in home.headers["content-security-policy"]
    assert client.get("/tasks").text == client.get("/tasks/").text == "tasks"
    assert "immutable" in client.get("/_next/static/a.js").headers["cache-control"]
    assert client.head("/tasks").status_code == 200
    assert client.post("/tasks").status_code == 405
    assert client.get("/tasks/new/__next.tasks.new.__PAGE__.txt").text == "page"
    assert client.get("/nope").status_code == 404
    assert client.get("/api/nope").json() == {"detail": "Not found."}
    for path in ("/../secret.txt", "/%2e%2e/secret.txt", "/..%2fsecret.txt", "/..%5csecret.txt"):
        assert client.get(path).text != "secret"
