"""Runs the published client against a real server over HTTP."""

import os
import subprocess
import sys
import threading
import time
from collections.abc import Iterator
from pathlib import Path

import pytest
import uvicorn
from conftest import Api
from helpers import GREEN, RED

from app.main import app

ROOT = Path(__file__).parents[2]
SCRIPT = ROOT / "integrations" / "done_checker.py"


@pytest.fixture
def server() -> Iterator[str]:
    instance = uvicorn.Server(uvicorn.Config(app, port=0, log_config=None))
    thread = threading.Thread(target=instance.run)
    thread.start()
    deadline = time.monotonic() + 20
    while not instance.started and time.monotonic() < deadline:
        time.sleep(0.05)
    yield f"http://127.0.0.1:{instance.servers[0].sockets[0].getsockname()[1]}"
    instance.should_exit = True
    thread.join(timeout=20)


def run(server: str, token: str, folder: Path, output: str) -> subprocess.CompletedProcess[str]:
    (folder / "task.md").write_text("- All tests pass")
    (folder / "response.md").write_text("Done. All tests pass.")
    (folder / "run.txt").write_text(output)
    arguments = [
        "--title",
        "CI",
        "--task",
        "task.md",
        "--response",
        "response.md",
        "--evidence",
        "test_results=run.txt",
    ]
    environment = {**os.environ, "DONE_CHECKER_URL": server, "DONE_CHECKER_TOKEN": token}
    return subprocess.run(  # noqa: S603
        [sys.executable, str(SCRIPT), *arguments],
        cwd=folder,
        env=environment,
        capture_output=True,
        text=True,
        timeout=60,
    )


def test_the_exit_code_follows_the_evidence(api: Api, server: str, tmp_path: Path) -> None:
    token = api.call("POST", "/auth/tokens", 201, json={"name": "ci"})["token"]
    good = run(server, token, tmp_path, GREEN)
    assert (good.returncode, good.stdout.splitlines()[0]) == (0, "completed: 100%"), good.stderr
    bad = run(server, token, tmp_path, RED)
    assert (bad.returncode, bad.stdout.splitlines()[0]) == (1, "false_completion: 0%"), bad.stderr


def test_a_wrong_token_is_an_error_not_a_result(server: str, tmp_path: Path) -> None:
    result = run(server, "dck_wrong", tmp_path, GREEN)
    assert result.returncode == 2
    assert "401" in result.stderr


def test_the_token_is_never_sent_over_plain_http(tmp_path: Path) -> None:
    result = run("http://example.com", "dck_x", tmp_path, GREEN)
    assert result.returncode == 2
    assert "https://" in result.stderr
