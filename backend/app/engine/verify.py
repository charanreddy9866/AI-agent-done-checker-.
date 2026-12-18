"""The deterministic verdict. The same input always gives the same result, with no AI and no network."""

from collections.abc import Iterable
from datetime import UTC, datetime

from .claims import ResponseAnalysis, analyze_response, find_injection
from .criteria import categories_for
from .evidence import Finding, analyze_evidence
from .text import excerpt, keywords, overlap, redact
from .types import (
    AiReview,
    Category,
    ClaimResult,
    CriterionInput,
    CriterionResult,
    CriterionStatus,
    EvidenceKind,
    EvidenceState,
    Report,
    Risk,
    RiskAssessment,
    Status,
    VerificationInput,
)

RELEVANCE = 0.5
POINTS = {
    CriterionStatus.PASSED: 1.0,
    CriterionStatus.PARTIAL: 0.5,
    CriterionStatus.FAILED: 0.0,
    CriterionStatus.UNVERIFIED: 0.0,
}
_STATUS_FOR = {
    EvidenceState.VERIFIED: CriterionStatus.PASSED,
    EvidenceState.PARTIAL: CriterionStatus.PARTIAL,
    EvidenceState.UNVERIFIED: CriterionStatus.UNVERIFIED,
    EvidenceState.CONTRADICTED: CriterionStatus.FAILED,
}
NEEDED = {
    Category.CODE: "source files or a diff that cover this",
    Category.TESTS: "test output that shows passing tests",
    Category.PUSH: "the GitHub commit URL",
    Category.DEPLOY: "the public URL",
    Category.API: "the public URL or an HTTP response",
    Category.MIGRATION: "the migration output",
    Category.DOCS: "the document itself",
}
# These are about wording that fits one specific subject. The rest are proven by their result alone.
_SUBJECT_SPECIFIC = {Category.CODE, Category.DOCS}


def _relevant(category: Category, words: frozenset[str], finding: Finding) -> bool:
    return category not in _SUBJECT_SPECIFIC or overlap(words, finding.words) >= RELEVANCE


def _judge(text: str, findings: list[Finding]) -> tuple[EvidenceState, list[Category], list[str], str]:
    """Compares one statement with all the evidence."""
    needed = categories_for(text)
    words = keywords(text)
    used: dict[str, None] = {}
    strong: list[Category] = []
    weak: list[Category] = []
    against: list[str] = []

    for category in needed:
        for finding in findings:
            if category in finding.against:
                against.append(finding.problems[0] if finding.problems else finding.detail)
                used[finding.id] = None
        supporters = [f for f in findings if _relevant(category, words, f)]
        strong_hits = [f for f in supporters if category in f.strong]
        weak_hits = [f for f in supporters if category in f.weak]
        if strong_hits:
            strong.append(category)
        elif weak_hits:
            weak.append(category)
        for finding in strong_hits or weak_hits:
            used[finding.id] = None

    # A failing test that names the subject disproves the statement, even if the code exists.
    for finding in findings:
        for failure in finding.failures:
            if len(words & keywords(failure)) >= 2 and overlap(words, keywords(failure)) >= RELEVANCE:
                against.append(f"A related test fails: {failure}")
                used[finding.id] = None

    ids = list(used)
    if against:
        return EvidenceState.CONTRADICTED, needed, ids, against[0]
    missing = [c for c in needed if c not in strong]
    if not missing:
        return EvidenceState.VERIFIED, needed, ids, "The evidence supports this."
    wanted = " and ".join(NEEDED[c] for c in missing)
    if strong or weak:
        return EvidenceState.PARTIAL, needed, ids, f"Partly supported. Still needed: {wanted}."
    return EvidenceState.UNVERIFIED, needed, ids, f"No evidence. Needed: {wanted}."


def _criterion(item: CriterionInput, findings: list[Finding]) -> CriterionResult:
    state, needed, ids, reason = _judge(item.text, findings)
    return CriterionResult(
        id=item.id,
        text=item.text,
        weight=item.weight,
        status=_STATUS_FOR[state],
        evidence_state=state,
        required_evidence=needed,
        evidence_ids=ids,
        reason=reason,
    )


def completion_score(criteria: Iterable[CriterionResult]) -> int:
    """Weighted share of proven criteria. Partly proven counts half. Rounds down, so 100 means all of it."""
    items = list(criteria)
    total = sum(c.weight for c in items)
    return int(100 * sum(c.weight * POINTS[c.status] for c in items) / total) if total else 0


def _contradictions(
    response: ResponseAnalysis, claims: list[ClaimResult], findings: list[Finding]
) -> list[str]:
    result = [
        f'The agent says "{c.text}" but: {c.reason}' for c in claims if c.state is EvidenceState.CONTRADICTED
    ]
    if response.claims_done:
        result += [f'The agent claims completion but also says: "{text}"' for text in response.admissions]
    for category in Category:
        supporting = [f.source.name for f in findings if category in f.strong]
        opposing = [f.source.name for f in findings if category in f.against]
        if supporting and opposing:
            result.append(
                f"Evidence about {category.value} disagrees: "
                f"{excerpt(supporting[0], 80)} supports it, {excerpt(opposing[0], 80)} does not."
            )
    return list(dict.fromkeys(result))


def _status(
    criteria: list[CriterionResult],
    response: ResponseAnalysis,
    contradictions: list[str],
    problems: bool,
    needs_person: bool,
) -> Status:
    if not criteria or response.malformed:
        return Status.NEEDS_REVIEW
    statuses = {c.status for c in criteria}
    if CriterionStatus.FAILED in statuses:
        if response.claims_done:
            return Status.FALSE_COMPLETION
        return Status.PARTIAL if CriterionStatus.PASSED in statuses else Status.FAILED
    if statuses == {CriterionStatus.UNVERIFIED}:
        return Status.NEEDS_REVIEW
    if statuses != {CriterionStatus.PASSED}:
        return Status.PARTIAL
    if needs_person:
        return Status.NEEDS_REVIEW
    return Status.COMPLETED_WITH_ERRORS if contradictions or problems else Status.COMPLETED


_SUMMARY = {
    Status.COMPLETED: "Every criterion is backed by evidence.",
    Status.COMPLETED_WITH_ERRORS: "Every criterion is backed by evidence, but the evidence also shows problems.",
    Status.PARTIAL: "Some criteria are proven and some are not.",
    Status.FAILED: "The evidence shows that the task is not complete.",
    Status.FALSE_COMPLETION: "The agent says it is done, but the evidence shows otherwise.",
    Status.NEEDS_REVIEW: "There is not enough to decide automatically. A person has to check.",
}


def verify(data: VerificationInput, *, now: datetime | None = None) -> Report:
    response = analyze_response(data.agent_response)
    findings = [analyze_evidence(item) for item in data.evidence]
    criteria = [_criterion(item, findings) for item in data.criteria]
    claims = []
    for text in response.claims:
        state, needed, ids, reason = _judge(text, findings)
        claims.append(ClaimResult(text=text, categories=needed, state=state, evidence_ids=ids, reason=reason))

    contradictions = _contradictions(response, claims, findings)
    injection = find_injection(data.agent_response)
    for item in data.evidence:
        injection += find_injection(item.content)
    problems = [f"{excerpt(f.source.name, 80)}: {problem}" for f in findings for problem in f.problems]
    status = _status(criteria, response, contradictions, bool(problems), bool(injection))

    unsupported = [c for c in claims if c.state is EvidenceState.UNVERIFIED]
    failed = [c for c in criteria if c.status is CriterionStatus.FAILED]
    missing = [c for c in criteria if c.status is CriterionStatus.UNVERIFIED]

    return Report(
        task_id=data.task_id,
        title=data.title,
        original_task=data.description,
        expected_outcome=data.expected_outcome,
        agent_name=data.agent_name,
        agent_response=redact(data.agent_response),
        status=status,
        completion_score=completion_score(criteria),
        summary=_SUMMARY[status],
        criteria=criteria,
        passed_criteria=[c.text for c in criteria if c.status is CriterionStatus.PASSED],
        failed_criteria=[c.text for c in failed],
        missing_requirements=[c.text for c in missing],
        claims=claims,
        contradictions=contradictions,
        evidence=[f.summary() for f in findings],
        risk=_risk(status, response, contradictions, injection, problems, unsupported, findings),
        next_actions=_next_actions(criteria, response, injection, problems),
        ai_review=AiReview(status="not_configured"),
        verified_at=now or datetime.now(UTC),
    )


def _risk(
    status: Status,
    response: ResponseAnalysis,
    contradictions: list[str],
    injection: list[str],
    problems: list[str],
    unsupported: list[ClaimResult],
    findings: list[Finding],
) -> RiskAssessment:
    high: list[str] = []
    medium: list[str] = []
    if injection:
        high.append(f'Text in the submission tries to instruct the verifier: "{injection[0]}"')
    if status in (Status.FAILED, Status.FALSE_COMPLETION):
        high.append("The evidence contradicts completion.")
    if any("credential" in problem for problem in problems):
        high.append("The evidence contains a value that looks like a credential.")
    if response.malformed:
        medium.append(response.malformed)
    if contradictions and not high:
        medium.append(f"Contradictions found: {len(contradictions)}")
    if unsupported:
        medium.append(f"Claims without evidence: {len(unsupported)}")
    if response.hedges:
        medium.append(f'The agent sounds unsure: "{response.hedges[0]}"')
    if problems:
        medium.append(f"Problems found in the evidence: {len(problems)}")
    if any(f.source.kind is EvidenceKind.IMAGE for f in findings):
        medium.append("Images need a person to look at them.")
    if status is Status.NEEDS_REVIEW and not (high or medium):
        medium.append("There is not enough to decide automatically.")
    level = Risk.HIGH if high else Risk.MEDIUM if medium or status is Status.PARTIAL else Risk.LOW
    return RiskAssessment(level=level, reasons=high + medium)


def _next_actions(
    criteria: list[CriterionResult], response: ResponseAnalysis, injection: list[str], problems: list[str]
) -> list[str]:
    actions: list[str] = []
    if not criteria:
        actions.append("Add acceptance criteria, then run the verification again.")
    if response.malformed:
        actions.append("Ask the agent for a readable response.")
    if injection:
        actions.append("Read the submission yourself before you trust any of it.")
    for item in criteria:
        label = excerpt(item.text, 120)
        if item.status is CriterionStatus.FAILED:
            actions.append(f'Fix "{label}". {item.reason}')
        elif item.status in (CriterionStatus.UNVERIFIED, CriterionStatus.PARTIAL):
            wanted = " and ".join(NEEDED[c] for c in item.required_evidence)
            actions.append(f'Attach evidence for "{label}": {wanted}.')
    actions += [f"Resolve this problem. {problem}" for problem in problems[:10]]
    return actions or ["Nothing left to do."]
