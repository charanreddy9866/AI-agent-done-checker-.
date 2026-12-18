"""Client for the AI Agent Done Checker API. Needs only Python 3.10 or newer.

Use it from any agent framework: call verify() when your agent says that it is done.
As a command, it exits with 0 when the task is completed and with 1 otherwise, so it can stop a CI job.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import quote, urlsplit

TEXT_KINDS = ("test_results", "log", "source_file", "diff", "document", "http_check", "commit")


class DoneCheckerError(Exception):
    """The server refused the request or could not be reached."""


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """A redirect could send the token to another server."""

    def redirect_request(self, *_args: object, **_kwargs: object) -> None:
        return None


class DoneChecker:
    def __init__(self, url: str, token: str, timeout: float = 120) -> None:
        parts = urlsplit(url)
        if parts.scheme != "https" and parts.hostname not in ("localhost", "127.0.0.1"):
            raise ValueError("The server URL must start with https://")
        self._base = url.rstrip("/") + "/api/v1"
        self._token = token
        self._timeout = timeout
        self._opener = urllib.request.build_opener(_NoRedirect)

    def _call(self, method: str, path: str, body: object = None) -> dict:
        request = urllib.request.Request(  # noqa: S310 - the scheme is checked in __init__
            self._base + path,
            method=method,
            data=None if body is None else json.dumps(body).encode(),
            headers={"Authorization": f"Bearer {self._token}", "Content-Type": "application/json"},
        )
        try:
            with self._opener.open(request, timeout=self._timeout) as response:
                return json.loads(response.read())
        except urllib.error.HTTPError as error:
            detail = error.read().decode("utf-8", "replace")[:500]
            raise DoneCheckerError(f"HTTP {error.code}: {detail}") from error
        except (urllib.error.URLError, TimeoutError, ValueError) as error:
            raise DoneCheckerError(f"No usable answer from the server: {error}") from error

    def verify(
        self,
        title: str,
        task: str,
        response: str,
        criteria: list[str] | None = None,
        evidence: list[tuple[str, str, str]] | None = None,
        urls: dict[str, str] | None = None,
        agent_name: str = "",
    ) -> dict:
        """Creates a task, adds everything and returns the report.

        evidence holds (kind, name, content). Without criteria, the server finds them in the task.
        """
        if criteria is None:
            criteria = self._call("POST", "/criteria/suggest", {"description": task})["criteria"]
        body = {"title": title, "description": task, "criteria": [{"text": text} for text in criteria]}
        path = f"/tasks/{quote(self._call('POST', '/tasks', body)['id'])}"
        self._call("PUT", f"{path}/result", {"agent_name": agent_name, "agent_response": response})
        for kind, name, content in evidence or []:
            self._call("POST", f"{path}/evidence", {"kind": kind, "name": name, "content": content})
        for name, url in (urls or {}).items():
            self._call("POST", f"{path}/evidence/url", {"name": name, "url": url})
        return self._call("POST", f"{path}/verify")["report"]


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify an agent's work and exit with 1 unless it is completed.")
    parser.add_argument("--title", required=True)
    parser.add_argument("--task", required=True, type=Path, help="file with the task")
    parser.add_argument("--response", required=True, type=Path, help="file with the agent's final response")
    parser.add_argument("--criterion", action="append", help="repeat for each acceptance criterion")
    parser.add_argument("--evidence", action="append", default=[], metavar="KIND=FILE", help=", ".join(TEXT_KINDS))
    parser.add_argument("--url", action="append", default=[], help="public https URL that the server opens")
    args = parser.parse_args()
    evidence = []
    for item in args.evidence:
        kind, _, file = item.partition("=")
        if kind not in TEXT_KINDS or not file:
            parser.error(f"--evidence needs KIND=FILE with one of these kinds: {', '.join(TEXT_KINDS)}")
        evidence.append((kind, file, Path(file).read_text(encoding="utf-8")))
    try:
        client = DoneChecker(os.environ["DONE_CHECKER_URL"], os.environ["DONE_CHECKER_TOKEN"])
        report = client.verify(
            args.title,
            args.task.read_text(encoding="utf-8"),
            args.response.read_text(encoding="utf-8"),
            args.criterion,
            evidence,
            {url: url for url in args.url},
        )
    except KeyError as error:
        print(f"Set the environment variable {error.args[0]}.", file=sys.stderr)
        return 2
    except (DoneCheckerError, ValueError) as error:
        print(error, file=sys.stderr)
        return 2
    print(f"{report['status']}: {report['completion_score']}%\n{report['summary']}")
    for action in report["next_actions"]:
        print(f"- {action}")
    return 0 if report["status"] == "completed" else 1


if __name__ == "__main__":
    sys.exit(main())
