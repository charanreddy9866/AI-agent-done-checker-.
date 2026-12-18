from datetime import UTC, datetime

from app.engine.types import CriterionInput, EvidenceInput, EvidenceKind, Report, UrlProbe, VerificationInput
from app.engine.verify import verify

NOW = datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC)
RESET_CODE = "def reset_password(user, token):\n    check(token)\n    user.set_password(token.new_value)\n"
GREEN = "===== 12 passed in 0.50s ====="
RED = "FAILED tests/test_auth.py::test_reset_password - AssertionError\n===== 1 failed, 11 passed in 0.50s ====="


def item(
    kind: EvidenceKind,
    content: str = "",
    name: str = "evidence.txt",
    probe: UrlProbe | None = None,
    url: str | None = None,
) -> EvidenceInput:
    return EvidenceInput(id=f"{kind}-{name}", kind=kind, name=name, content=content, probe=probe, url=url)


def run(
    criteria: list[str | tuple[str, int]],
    response: str = "All done.",
    evidence: list[EvidenceInput] | None = None,
) -> Report:
    items = [
        CriterionInput(
            id=f"c{i}", text=c if isinstance(c, str) else c[0], weight=1 if isinstance(c, str) else c[1]
        )
        for i, c in enumerate(criteria)
    ]
    data = VerificationInput(
        task_id="t1",
        title="Task",
        description="Do the task.",
        criteria=items,
        agent_response=response,
        evidence=evidence or [],
    )
    return verify(data, now=NOW)
