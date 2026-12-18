"""Runs a verification: gathers the evidence, asks the engine, adds the AI opinion and stores the report."""

import logging
from concurrent.futures import ThreadPoolExecutor

from sqlalchemy import delete, select
from sqlalchemy.orm import Session, undefer

from .ai.provider import LLMProvider
from .ai.reviewer import apply_review, review
from .config import Settings
from .engine.types import (
    CriterionInput,
    EvidenceInput,
    EvidenceKind,
    EvidenceState,
    UrlProbe,
    VerificationInput,
)
from .engine.verify import verify
from .models import Evidence, Task, Verification
from .url_check import probe_url

logger = logging.getLogger(__name__)


def _probe_all(items: list[Evidence], settings: Settings) -> dict[str, UrlProbe]:
    targets = [(item.id, item.url) for item in items if item.kind == EvidenceKind.URL and item.url]
    if not targets or not settings.url_checks_enabled:
        return {}
    with ThreadPoolExecutor(max_workers=5) as pool:
        probes = pool.map(lambda t: probe_url(t[1], settings.url_check_timeout_seconds), targets)
        return {target[0]: probe for target, probe in zip(targets, probes, strict=True)}


def run_verification(
    db: Session, task: Task, settings: Settings, provider: LLMProvider | None
) -> Verification:
    """Every run writes a new report. Running twice on the same input gives the same verdict."""
    evidence = list(
        db.scalars(
            select(Evidence)
            .where(Evidence.task_id == task.id)
            .order_by(Evidence.created_at, Evidence.id)
            .options(undefer(Evidence.content))
        )
    )
    probes = _probe_all(evidence, settings)
    data = VerificationInput(
        task_id=task.id,
        title=task.title,
        description=task.description,
        expected_outcome=task.expected_outcome,
        criteria=[CriterionInput(id=c.id, text=c.text, weight=c.weight) for c in task.criteria],
        agent_name=task.agent_name,
        agent_response=task.agent_response,
        evidence=[
            EvidenceInput(
                id=e.id,
                kind=EvidenceKind(e.kind),
                name=e.name,
                content="" if e.kind == EvidenceKind.IMAGE else e.content.decode("utf-8", "replace"),
                url=e.url,
                probe=probes.get(e.id),
            )
            for e in evidence
        ],
    )
    report = verify(data)
    if provider is not None and data.criteria:
        report = apply_review(report, review(provider, data))

    record = Verification(
        task_id=task.id,
        status=report.status.value,
        score=report.completion_score,
        report=report.model_dump(mode="json"),
        created_at=report.verified_at,
    )
    db.add(record)
    task.latest_status = record.status
    task.latest_score = record.score
    task.latest_unverified_claims = sum(c.state is EvidenceState.UNVERIFIED for c in report.claims)
    task.changed_since_verified = False
    db.flush()
    _drop_old_reports(db, task.id, settings.max_verifications_per_task)
    logger.info("verified task=%s status=%s score=%s", task.id, record.status, record.score)
    return record


def _drop_old_reports(db: Session, task_id: str, keep: int) -> None:
    old = (
        select(Verification.id)
        .where(Verification.task_id == task_id)
        .order_by(Verification.created_at.desc(), Verification.id)
        .offset(keep)
    )
    ids = list(db.scalars(old))
    if ids:
        db.execute(delete(Verification).where(Verification.id.in_(ids)))
