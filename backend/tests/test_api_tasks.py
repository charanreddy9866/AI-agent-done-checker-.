from io import BytesIO
from typing import Any

import pytest
from conftest import API, Api
from helpers import GREEN, RED, RESET_CODE
from pypdf import PdfReader
from sqlalchemy import func, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app import service
from app.db import get_db, get_engine
from app.engine.types import UrlProbe
from app.main import app
from app.models import Evidence, Verification

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 20


def upload(api: Api, task: str, name: str, data: bytes, kind: str = "source_file", expect: int = 201) -> Any:
    return api.call(
        "POST", f"/tasks/{task}/evidence/upload", expect, data={"kind": kind}, files={"file": (name, data)}
    )


def test_create_read_update_delete(api: Api) -> None:
    task = api.task(["All tests pass"], expected_outcome="A working reset")
    api.call(
        "PATCH",
        f"/tasks/{task}",
        json={"title": "New title", "criteria": [{"text": "It is fast", "weight": 3}]},
    )
    loaded = api.call("GET", f"/tasks/{task}")
    assert loaded["title"] == "New title"
    assert loaded["expected_outcome"] == "A working reset"
    assert [(c["text"], c["weight"]) for c in loaded["criteria"]] == [("It is fast", 3)]
    api.call("DELETE", f"/tasks/{task}", 204)
    api.call("GET", f"/tasks/{task}", 404)


def test_deleting_a_task_removes_its_evidence_and_reports(api: Api) -> None:
    task = api.task(["All tests pass"])
    api.evidence(task, "test_results", "run.txt", GREEN)
    api.verify(task)
    api.call("DELETE", f"/tasks/{task}", 204)
    with Session(get_engine()) as db:
        assert db.scalar(select(func.count()).select_from(Evidence)) == 0
        assert db.scalar(select(func.count()).select_from(Verification)) == 0


def test_the_whole_workflow(api: Api) -> None:
    task = api.task(["People can reset a password", "All tests pass"])
    api.result(task, "Implemented password reset. All tests pass.")
    code = upload(api, task, "src/auth.py", RESET_CODE.encode())
    run = api.evidence(task, "test_results", "run.txt", GREEN)
    verification = api.verify(task)
    report = verification["report"]
    assert (report["status"], report["completion_score"]) == ("completed", 100)
    assert [c["evidence_ids"] for c in report["criteria"]] == [[code["id"]], [run]]
    assert api.call("GET", f"/verifications/{verification['id']}")["report"] == report
    summary = api.call("GET", "/tasks")["items"][0]
    assert (summary["latest_status"], summary["latest_score"]) == ("completed", 100)


def test_failing_tests_expose_a_false_claim(api: Api) -> None:
    task = api.task(["All tests pass"])
    api.result(task, "Done. All tests pass.")
    api.evidence(task, "test_results", "run.txt", RED)
    report = api.verify(task)["report"]
    assert report["status"] == "false_completion"
    assert report["claims"][-1]["state"] == "contradicted"


def test_running_twice_keeps_both_reports(api: Api) -> None:
    task = api.task(["All tests pass"])
    api.evidence(task, "test_results", "run.txt", GREEN)
    first, second = api.verify(task), api.verify(task)
    assert first["id"] != second["id"]
    first["report"].pop("verified_at")
    second["report"].pop("verified_at")
    assert first["report"] == second["report"]
    history = api.call("GET", f"/tasks/{task}/verifications")
    assert [v["id"] for v in history] == [second["id"], first["id"]]


def test_history_is_limited(api: Api, settings: Any) -> None:
    settings(max_verifications_per_task=2)
    task = api.task(["All tests pass"])
    ids = [api.verify(task)["id"] for _ in range(3)]
    assert [v["id"] for v in api.call("GET", f"/tasks/{task}/verifications")] == [ids[2], ids[1]]


def test_changes_mark_the_verdict_as_outdated(api: Api) -> None:
    task = api.task(["All tests pass"])
    assert api.call("GET", f"/tasks/{task}")["changed_since_verified"] is False
    api.verify(task)
    evidence = api.evidence(task, "test_results", "run.txt", GREEN)
    assert api.call("GET", f"/tasks/{task}")["changed_since_verified"] is True
    api.verify(task)
    assert api.call("GET", f"/tasks/{task}")["changed_since_verified"] is False
    api.call("DELETE", f"/tasks/{task}/evidence/{evidence}", 204)
    assert api.call("GET", f"/tasks/{task}")["changed_since_verified"] is True


def test_no_criteria_still_gives_a_useful_report(api: Api) -> None:
    report = api.verify(api.task())["report"]
    assert report["status"] == "needs_human_review"
    assert "Add acceptance criteria" in report["next_actions"][0]


def test_urls_are_opened_at_verification_time(api: Api, monkeypatch: pytest.MonkeyPatch) -> None:
    opened = []

    def fake(url: str, _timeout: float) -> UrlProbe:
        opened.append(url)
        return UrlProbe(ok=True, status_code=200, detail="This server opened the URL and got HTTP 200.")

    monkeypatch.setattr(service, "probe_url", fake)
    task = api.task(["The site is deployed"])
    api.result(task, "The site is deployed.")
    api.call("POST", f"/tasks/{task}/evidence/url", 201, json={"name": "Site", "url": "https://example.com/"})
    report = api.verify(task)["report"]
    assert opened == ["https://example.com/"]
    assert report["status"] == "completed"
    assert report["evidence"][0]["observed"] is True


@pytest.mark.parametrize(
    "url",
    ["http://example.com", "javascript:alert(1)", "https://user:pw@example.com", "ftp://example.com", "x"],
)
def test_unsafe_urls_are_refused(api: Api, url: str) -> None:
    api.call("POST", f"/tasks/{api.task()}/evidence/url", 422, json={"name": "Site", "url": url})


def test_other_people_cannot_reach_a_task(api: Api) -> None:
    task = api.task(["All tests pass"])
    evidence = api.evidence(task, "log", "log.txt", "hello")
    verification = api.verify(task)["id"]
    other = Api("other@example.com")
    for method, path, body in [
        ("GET", f"/tasks/{task}", None),
        ("PATCH", f"/tasks/{task}", {"title": "x"}),
        ("DELETE", f"/tasks/{task}", None),
        ("PUT", f"/tasks/{task}/result", {"agent_response": "x"}),
        ("POST", f"/tasks/{task}/verify", None),
        ("GET", f"/tasks/{task}/verifications", None),
        ("GET", f"/tasks/{task}/evidence/{evidence}/content", None),
        ("DELETE", f"/tasks/{task}/evidence/{evidence}", None),
        ("GET", f"/verifications/{verification}", None),
        ("GET", f"/verifications/{verification}/export", None),
    ]:
        other.call(method, path, 404, json=body)
    assert other.call("GET", "/tasks")["total"] == 0
    assert api.call("GET", f"/tasks/{task}")["title"] == "Add password reset"


@pytest.mark.parametrize(
    ("name", "data", "kind"),
    [
        ("run.exe", b"MZ", "log"),
        ("photo.png", b"<script>", "image"),
        ("photo.png", PNG, "log"),
        ("notes.txt", b"\xff\xfe\x00", "log"),
        ("notes.txt", b"a\x00b", "log"),
        ("empty.txt", b"", "log"),
        ("page.svg", b"<svg onload=alert(1)>", "image"),
        ("notes.txt", b"hi", "nonsense"),
    ],
)
def test_invalid_files_are_refused(api: Api, name: str, data: bytes, kind: str) -> None:
    task = api.task()
    upload(api, task, name, data, kind, 422)
    assert api.call("GET", f"/tasks/{task}")["evidence"] == []


def test_large_files_are_refused(api: Api, settings: Any) -> None:
    settings(max_upload_bytes=1_000)
    upload(api, api.task(), "big.txt", b"a" * 1_001, "log", 413)


def test_huge_requests_are_stopped_early(api: Api) -> None:
    response = api.http.post(f"{API}/tasks", content=b"a" * 3_000_000)
    assert response.status_code == 413
    chunks = (b"a" * 100_000 for _ in range(30))
    assert api.http.post(f"{API}/tasks", content=chunks).status_code == 413


def test_downloads_never_run_in_the_browser(api: Api) -> None:
    task = api.task()
    evidence = upload(api, task, "../../etc/page.html", b"<script>alert(1)</script>")
    assert evidence["name"] == "etc/page.html"
    response = api.http.get(f"{API}/tasks/{task}/evidence/{evidence['id']}/content")
    assert response.headers["content-type"].startswith("text/plain")
    assert response.headers["content-disposition"].startswith("attachment")
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.content == b"<script>alert(1)</script>"


def test_malicious_text_is_stored_as_plain_data(api: Api) -> None:
    attack = "'); DROP TABLE tasks; -- <script>alert(1)</script>"
    task = api.task(title=attack)
    assert api.call("GET", "/tasks", params={"q": "DROP TABLE"})["items"][0]["title"] == attack
    assert api.call("GET", "/tasks", params={"q": "%"})["total"] == 0
    verification = api.verify(task)["id"]
    assert api.http.get(f"{API}/verifications/{verification}/export?format=pdf").content.startswith(b"%PDF")


@pytest.mark.parametrize(
    "body",
    [
        {"title": "", "description": "D"},
        {"title": "T" * 201, "description": "D"},
        {"title": "T\x00", "description": "D"},
        {"title": "T", "description": "D", "owner_id": "x"},
        {"title": "T", "description": "D", "criteria": [{"text": "Valid text", "weight": 9}]},
        {"title": "T", "description": "D", "criteria": [{"text": "Valid text"}] * 51},
        [],
    ],
)
def test_invalid_tasks_are_refused(api: Api, body: Any) -> None:
    api.call("POST", "/tasks", 422, json=body)


def test_limits(api: Api, settings: Any) -> None:
    settings(max_tasks_per_user=1, max_evidence_per_task=1)
    task = api.task()
    api.call("POST", "/tasks", 409, json={"title": "T", "description": "D"})
    api.evidence(task, "log", "a.txt", "a")
    api.call("POST", f"/tasks/{task}/evidence", 409, json={"kind": "log", "name": "b.txt", "content": "b"})
    settings(writes_per_minute=1)
    api.call("PATCH", f"/tasks/{task}", 429, json={"title": "x"})


def test_export_json_and_pdf(api: Api) -> None:
    task = api.task(["All tests pass"])
    api.result(task, "Done. <b>All</b> tests pass & more. 日本語")
    api.evidence(task, "test_results", "run.txt", RED)
    verification = api.verify(task)
    exported = api.http.get(f"{API}/verifications/{verification['id']}/export?format=json")
    assert exported.json() == verification["report"]
    assert verification["id"] in exported.headers["content-disposition"]

    pdf = api.http.get(f"{API}/verifications/{verification['id']}/export?format=pdf")
    assert pdf.headers["content-type"] == "application/pdf"
    text = " ".join(page.extract_text() for page in PdfReader(BytesIO(pdf.content)).pages)
    assert "Reported done, but not done" in text
    assert task in text
    assert "<b>All</b> tests pass & more" in text


def test_search_filter_and_paging(api: Api) -> None:
    first = api.task(["All tests pass"], title="Alpha")
    api.task(title="Beta")
    api.evidence(first, "test_results", "run.txt", GREEN)
    api.verify(first)
    assert [t["title"] for t in api.call("GET", "/tasks?q=ALPH")["items"]] == ["Alpha"]
    page = api.call("GET", "/tasks?page_size=1&page=2")
    assert (page["total"], len(page["items"])) == (2, 1)
    api.call("GET", "/tasks?status=nonsense", 422)
    assert api.call("GET", "/tasks?status=needs_human_review")["total"] == 1


def test_dashboard_counts(api: Api) -> None:
    assert api.call("GET", "/dashboard")["total_tasks"] == 0
    good = api.task(["All tests pass"])
    api.result(good, "Tests pass.")
    api.evidence(good, "test_results", "run.txt", GREEN)
    api.verify(good)
    bad = api.task(["All tests pass"])
    api.result(bad, "Tests pass. The site is deployed.")
    api.evidence(bad, "test_results", "run.txt", RED)
    api.verify(bad)
    api.task()
    Api("other@example.com").task()

    data = api.call("GET", "/dashboard")
    assert (data["total_tasks"], data["evaluated"], data["completed"], data["failed"]) == (3, 2, 1, 1)
    assert data["unverified_claims"] == 1
    assert [r["task_id"] for r in data["recent"]] == [bad, good]
    assert len(data["trend"]) == 14
    assert (data["trend"][-1]["completed"], data["trend"][-1]["other"]) == (1, 1)


def test_a_database_outage_gives_a_clear_error(api: Api) -> None:
    def broken() -> Any:
        raise OperationalError("SELECT secret_table", {}, Exception("password=hunter2"))

    app.dependency_overrides[get_db] = broken
    for path in (f"{API}/tasks", "/health/ready"):
        response = api.http.get(path)
        assert response.status_code == 503
        assert response.json() == {"detail": "The database is not available. Try again later."}
    assert api.http.get("/health").status_code == 200


def test_unexpected_errors_do_not_leak_details(api: Api) -> None:
    def broken() -> Any:
        raise RuntimeError("internal secret")

    app.dependency_overrides[get_db] = broken
    response = api.http.get(f"{API}/tasks")
    assert response.status_code == 500
    assert "internal secret" not in response.text


def test_health(anonymous: Api) -> None:
    assert anonymous.http.get("/health").json() == {"status": "ok"}
    assert anonymous.http.get("/health/ready").json()["database"] == "ok"
