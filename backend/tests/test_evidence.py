import pytest
from helpers import GREEN, RED, RESET_CODE, item

from app.engine.evidence import analyze_evidence
from app.engine.test_output import parse_test_output
from app.engine.types import Category, EvidenceKind, UrlProbe

K = EvidenceKind


@pytest.mark.parametrize(
    ("output", "passed", "failed", "skipped"),
    [
        ("===== 1 failed, 5 passed, 2 skipped in 0.12s =====", 5, 1, 2),
        ("5 passed in 0.12s", 5, 0, 0),
        ("Test Suites: 1 passed, 1 total\nTests:       1 failed, 2 skipped, 5 passed, 8 total", 5, 1, 2),
        (" Test Files  1 passed (1)\n      Tests  6 passed (6)", 6, 0, 0),
        ("  5 passing (20ms)\n  1 failing", 5, 1, 0),
        ("# tests 3\n# pass 2\n# fail 1\n# skipped 0", 2, 1, 0),
        ("ok  \texample.com/a\t0.01s\n--- FAIL: TestB (0.00s)\nFAIL\nFAIL\texample.com/b\t0.01s", 1, 1, 0),
        ("test result: ok. 5 passed; 0 failed; 1 ignored; 0 measured", 5, 0, 1),
        ("Ran 7 tests in 0.1s\n\nFAILED (failures=1, errors=1)", 5, 2, 0),
        ("\x1b[32m===== 3 passed in 0.01s =====\x1b[0m", 3, 0, 0),
        ("Test Suites: 1 failed, 1 total\nTests:       0 total", 0, 1, 0),
    ],
)
def test_test_runner_output_is_understood(output: str, passed: int, failed: int, skipped: int) -> None:
    result = parse_test_output(output)
    assert (result.passed, result.failed, result.skipped, result.recognized) == (
        passed,
        failed,
        skipped,
        True,
    )


def test_plain_text_is_not_mistaken_for_a_test_run() -> None:
    result = parse_test_output("I ran it and 5 passed, trust me")
    assert not result.recognized
    assert Category.TESTS not in analyze_evidence(item(K.TEST_RESULTS, "Everything passed!")).strong


def test_passing_and_failing_runs() -> None:
    assert analyze_evidence(item(K.TEST_RESULTS, GREEN)).strong == {Category.TESTS}
    red = analyze_evidence(item(K.TEST_RESULTS, RED))
    assert red.against == {Category.TESTS}
    assert not red.strong


def test_a_run_without_tests_proves_nothing() -> None:
    finding = analyze_evidence(item(K.TEST_RESULTS, "===== no tests ran in 0.01s ====="))
    assert not finding.strong
    assert "No tests ran." in finding.problems


def test_real_code_is_strong_and_a_stub_is_weak() -> None:
    assert analyze_evidence(item(K.SOURCE_FILE, RESET_CODE, "auth.py")).strong == {Category.CODE}
    stub = analyze_evidence(item(K.SOURCE_FILE, "def reset():\n    raise NotImplementedError", "auth.py"))
    assert not stub.strong
    assert stub.weak == {Category.CODE}


def test_only_added_lines_of_a_diff_count() -> None:
    diff = (
        "diff --git a/app.py b/app.py\n--- a/app.py\n+++ b/app.py\n@@ -1,2 +1,2 @@\n"
        "-def reset_password(): pass\n+def export_invoice(): return invoice\n"
    )
    finding = analyze_evidence(item(K.DIFF, diff))
    assert finding.strong == {Category.CODE}
    assert "invoic" in finding.words
    assert "password" not in finding.words


def test_text_that_is_not_a_diff_is_rejected() -> None:
    finding = analyze_evidence(item(K.DIFF, "I changed app.py"))
    assert not finding.strong
    assert finding.problems


@pytest.mark.parametrize(
    ("probe", "strong", "against"),
    [
        (UrlProbe(ok=True, status_code=200, detail="ok"), {Category.DEPLOY, Category.API}, set()),
        (UrlProbe(ok=False, status_code=500, detail="bad"), set(), {Category.DEPLOY, Category.API}),
        (UrlProbe(ok=False, detail="no answer"), set(), set()),
        (None, set(), set()),
    ],
)
def test_a_url_counts_only_when_this_server_opened_it(
    probe: UrlProbe | None, strong: set[Category], against: set[Category]
) -> None:
    finding = analyze_evidence(item(K.URL, url="https://example.com", probe=probe))
    assert (finding.strong, finding.against) == (strong, against)


def test_push_output_is_weak_but_a_confirmed_commit_is_strong() -> None:
    pushed = analyze_evidence(item(K.COMMIT, "   1a2b3c4..5d6e7f8  main -> main"))
    assert (pushed.strong, pushed.weak) == (set(), {Category.PUSH})
    rejected = analyze_evidence(item(K.COMMIT, " ! [rejected]        main -> main (fetch first)"))
    assert rejected.against == {Category.PUSH}
    url = "https://github.com/o/r/commit/1a2b3c4d"
    confirmed = analyze_evidence(item(K.URL, url=url, probe=UrlProbe(ok=True, status_code=200, detail="ok")))
    assert confirmed.strong == {Category.PUSH}


def test_migration_and_http_evidence() -> None:
    ran = "INFO  [alembic.runtime.migration] Running upgrade 0001 -> 0002, Add column"
    assert Category.MIGRATION in analyze_evidence(item(K.LOG, ran)).strong
    assert Category.MIGRATION in analyze_evidence(item(K.LOG, "Migration 0002 failed: locked")).against
    assert analyze_evidence(item(K.HTTP_CHECK, "HTTP/1.1 200 OK")).strong == {Category.API}
    assert analyze_evidence(item(K.HTTP_CHECK, '{"status_code": 503}')).against == {Category.API}


def test_empty_files_prove_nothing() -> None:
    assert not analyze_evidence(item(K.SOURCE_FILE, "  \n", "auth.py")).strong


def test_credentials_in_evidence_are_reported_but_never_repeated() -> None:
    key = "AKIA" + "ABCDEFGHIJKLMNOP"
    finding = analyze_evidence(item(K.LOG, f"FATAL could not use {key}"))
    assert any("credential" in problem for problem in finding.problems)
    assert key not in str(finding.summary())
