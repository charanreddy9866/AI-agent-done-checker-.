import os
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

os.environ.update(
    ENVIRONMENT="test",
    COOKIE_SECURE="false",
    LLM_PROVIDER="none",
    URL_CHECKS_ENABLED="true",
    BOOTSTRAP_ADMIN_EMAIL="",
)
os.environ["DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL", "sqlite:///./test.db")

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import delete, update
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_engine
from app.main import app
from app.models import Base, User
from app.ratelimit import limiter

BACKEND = Path(__file__).parent.parent
PASSWORD = "correct horse battery"
API = "/api/v1"


@pytest.fixture(scope="session", autouse=True)
def schema() -> Iterator[None]:
    """Builds the schema with the real migrations, then checks that they can be undone."""
    Base.metadata.drop_all(get_engine())
    config = Config(str(BACKEND / "alembic.ini"))
    command.stamp(config, "base", purge=True)
    command.upgrade(config, "head")
    yield
    command.downgrade(config, "base")
    get_engine().dispose()


@pytest.fixture(autouse=True)
def clean() -> Iterator[None]:
    limiter.clear()
    yield
    app.dependency_overrides.clear()
    with Session(get_engine()) as db:
        for table in reversed(Base.metadata.sorted_tables):
            db.execute(delete(table))
        db.commit()


@pytest.fixture
def settings(monkeypatch: pytest.MonkeyPatch) -> Any:
    """Lets a test change settings. monkeypatch puts the old values back."""

    def change(**values: object) -> None:
        for name, value in values.items():
            monkeypatch.setattr(get_settings(), name, value)

    return change


class Api:
    """A browser-like client: keeps the session cookie and sends the CSRF token."""

    def __init__(self, email: str | None = None, role: str = "member") -> None:
        self.http = TestClient(app, raise_server_exceptions=False)
        self.user_id = ""
        if email:
            response = self.http.post(f"{API}/auth/register", json={"email": email, "password": PASSWORD})
            assert response.status_code == 201, response.text
            self.http.headers["X-CSRF-Token"] = response.json()["csrf_token"]
            self.user_id = response.json()["user"]["id"]
            if role != "member":
                with Session(get_engine()) as db:
                    db.execute(update(User).where(User.id == self.user_id).values(role=role))
                    db.commit()

    def call(self, method: str, path: str, expect: int = 200, **kwargs: Any) -> Any:
        response = self.http.request(method, f"{API}{path}", **kwargs)
        assert response.status_code == expect, f"{method} {path}: {response.status_code} {response.text}"
        is_json = response.headers.get("content-type", "").startswith("application/json")
        return response.json() if is_json and response.content else response

    def task(self, criteria: list[str] | None = None, **fields: Any) -> str:
        body = {
            "title": "Add password reset",
            "description": "Let people reset a forgotten password.",
            "criteria": [{"text": text} for text in (criteria or [])],
            **fields,
        }
        return str(self.call("POST", "/tasks", 201, json=body)["id"])

    def result(self, task_id: str, text: str) -> None:
        self.call("PUT", f"/tasks/{task_id}/result", json={"agent_name": "agent", "agent_response": text})

    def evidence(self, task_id: str, kind: str, name: str, content: str) -> str:
        body = {"kind": kind, "name": name, "content": content}
        return str(self.call("POST", f"/tasks/{task_id}/evidence", 201, json=body)["id"])

    def verify(self, task_id: str) -> Any:
        return self.call("POST", f"/tasks/{task_id}/verify", 201)


@pytest.fixture
def api() -> Api:
    return Api("owner@example.com")


@pytest.fixture
def anonymous() -> Api:
    return Api()
