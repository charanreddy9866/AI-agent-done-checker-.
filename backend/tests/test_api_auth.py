from datetime import timedelta

import pytest
from conftest import API, PASSWORD, Api
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.config import Settings
from app.db import get_engine
from app.main import app, create_first_admin
from app.models import ApiToken, AuditEvent, User, UserSession, utcnow
from app.security import hash_token


def test_register_login_logout(api: Api) -> None:
    assert api.call("GET", "/auth/me")["user"]["email"] == "owner@example.com"
    api.call("POST", "/auth/logout", 204)
    api.call("GET", "/auth/me", 401)
    again = api.call("POST", "/auth/login", json={"email": " Owner@Example.com ", "password": PASSWORD})
    assert again["user"]["id"] == api.user_id


def test_logout_ends_the_session_on_the_server(api: Api) -> None:
    stolen = dict(api.http.cookies)
    api.call("POST", "/auth/logout", 204)
    assert TestClient(app, cookies=stolen).get(f"{API}/auth/me").status_code == 401


def test_passwords_and_tokens_are_stored_as_hashes(api: Api) -> None:
    token = api.call("POST", "/auth/tokens", 201, json={"name": "ci"})["token"]
    with Session(get_engine()) as db:
        user = db.scalars(select(User)).one()
        assert user.password_hash.startswith("$argon2id$")
        assert db.scalars(select(ApiToken)).one().token_hash == hash_token(token)
        assert db.scalars(select(UserSession)).one().token_hash not in api.http.cookies.values()


def test_the_cookie_is_protected(anonymous: Api) -> None:
    body = {"email": "a@example.com", "password": PASSWORD}
    cookie = anonymous.http.post(f"{API}/auth/register", json=body).headers["set-cookie"].lower()
    assert "httponly" in cookie
    assert "samesite=strict" in cookie


def test_wrong_password_and_unknown_user_look_the_same(api: Api, anonymous: Api) -> None:
    known = anonymous.call(
        "POST", "/auth/login", 401, json={"email": "owner@example.com", "password": "x" * 12}
    )
    unknown = anonymous.call(
        "POST", "/auth/login", 401, json={"email": "nobody@example.com", "password": "x" * 12}
    )
    assert known == unknown


@pytest.mark.parametrize(
    "body",
    [
        {"email": "a@example.com", "password": "tiny-pw"},
        {"email": "not-an-email", "password": PASSWORD},
        {"email": "a@example.com", "password": PASSWORD, "role": "admin"},
        {"email": "a@example.com"},
    ],
)
def test_bad_registrations_are_refused_without_echoing_input(anonymous: Api, body: dict[str, str]) -> None:
    response = anonymous.http.post(f"{API}/auth/register", json=body)
    assert response.status_code == 422
    assert body.get("password", "-none-") not in response.text


def test_an_email_can_register_once(api: Api, anonymous: Api) -> None:
    anonymous.call("POST", "/auth/register", 409, json={"email": "OWNER@example.com", "password": PASSWORD})


def test_registration_can_be_closed(anonymous: Api, settings: object) -> None:
    settings(allow_registration=False)  # type: ignore[operator]
    anonymous.call("POST", "/auth/register", 403, json={"email": "a@example.com", "password": PASSWORD})


def test_login_attempts_are_limited(anonymous: Api, settings: object) -> None:
    settings(login_attempts_per_15_minutes=3)  # type: ignore[operator]
    body = {"email": "a@example.com", "password": "wrong password"}
    for _ in range(3):
        anonymous.call("POST", "/auth/login", 401, json=body)
    response = anonymous.http.post(f"{API}/auth/login", json=body)
    assert response.status_code == 429
    assert int(response.headers["retry-after"]) > 0


def test_changes_need_the_csrf_token(api: Api) -> None:
    body = {"title": "T", "description": "D"}
    del api.http.headers["X-CSRF-Token"]
    for value in (b"", b"wrong", bytes([0xE9])):
        api.call("POST", "/tasks", 403, json=body, headers={b"X-CSRF-Token": value})
    assert api.call("GET", "/tasks")["total"] == 0


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", "/tasks"),
        ("POST", "/tasks"),
        ("GET", "/tasks/x"),
        ("POST", "/tasks/x/verify"),
        ("GET", "/verifications/x"),
        ("GET", "/dashboard"),
        ("GET", "/admin/users"),
        ("POST", "/criteria/suggest"),
    ],
)
def test_everything_needs_a_sign_in(anonymous: Api, method: str, path: str) -> None:
    anonymous.call(method, path, 401)


def test_api_tokens_work_without_csrf_and_can_be_revoked(api: Api, anonymous: Api) -> None:
    created = api.call("POST", "/auth/tokens", 201, json={"name": "ci"})
    headers = {"Authorization": f"Bearer {created['token']}"}
    anonymous.call("POST", "/tasks", 201, headers=headers, json={"title": "T", "description": "D"})
    listed = api.call("GET", "/auth/tokens")
    assert "token" not in listed[0]
    assert listed[0]["last_used_at"]
    api.call("DELETE", f"/auth/tokens/{created['id']}", 204)
    anonymous.call("GET", "/tasks", 401, headers=headers)


def test_expired_sessions_are_refused(api: Api) -> None:
    with Session(get_engine()) as db:
        db.execute(update(UserSession).values(expires_at=utcnow() - timedelta(seconds=1)))
        db.commit()
    api.call("GET", "/auth/me", 401)


def test_roles(api: Api) -> None:
    admin = Api("admin@example.com", role="admin")
    viewer = Api("viewer@example.com", role="viewer")
    viewer.call("POST", "/tasks", 403, json={"title": "T", "description": "D"})
    viewer.call("GET", "/tasks")
    api.call("GET", "/admin/users", 403)
    api.call("PATCH", f"/admin/users/{api.user_id}", 403, json={"role": "admin"})
    assert len(admin.call("GET", "/admin/users")) == 3
    admin.call("PATCH", f"/admin/users/{admin.user_id}", 409, json={"role": "member"})
    admin.call("PATCH", f"/admin/users/{api.user_id}", json={"is_active": False})
    api.call("GET", "/tasks", 401)


def test_the_audit_log_records_changes_without_secrets(api: Api) -> None:
    task = api.task()
    admin = Api("admin@example.com", role="admin")
    events = admin.call("GET", "/admin/audit")
    assert {"user.register", "task.create"} <= {e["action"] for e in events}
    assert any(e["target"] == task and e["actor_id"] == api.user_id for e in events)
    assert PASSWORD not in str(events)
    with Session(get_engine()) as db:
        assert db.scalars(select(AuditEvent)).first() is not None


def test_the_first_admin_is_created_once(anonymous: Api) -> None:
    config = Settings(bootstrap_admin_email="root@example.com", bootstrap_admin_password="first password 1")  # type: ignore[arg-type]
    create_first_admin(config)
    create_first_admin(config.model_copy(update={"bootstrap_admin_password": None}))
    create_first_admin(config)
    body = {"email": "root@example.com", "password": "first password 1"}
    assert anonymous.call("POST", "/auth/login", json=body)["user"]["role"] == "admin"


def test_forwarded_addresses_are_trusted_only_when_configured(api: Api, settings: object) -> None:
    admin = Api("admin@example.com", role="admin")
    spoof = {"X-Forwarded-For": "6.6.6.6, 5.5.5.5"}
    api.call("POST", "/tasks", 201, headers=spoof, json={"title": "T", "description": "D"})
    assert admin.call("GET", "/admin/audit")[0]["ip"] not in ("6.6.6.6", "5.5.5.5")
    settings(trusted_proxy_hops=1)  # type: ignore[operator]
    api.call("POST", "/tasks", 201, headers=spoof, json={"title": "T", "description": "D"})
    assert admin.call("GET", "/admin/audit")[0]["ip"] == "5.5.5.5"
    twice = [("X-Forwarded-For", "6.6.6.6"), ("X-Forwarded-For", "4.4.4.4"), *api.http.headers.items()]
    api.call("POST", "/tasks", 201, headers=twice, json={"title": "T", "description": "D"})
    assert admin.call("GET", "/admin/audit")[0]["ip"] == "4.4.4.4"
