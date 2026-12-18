"""Types that go into and come out of the engine. The report is stored and exported exactly as defined here."""

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, Field


class EvidenceKind(StrEnum):
    TEST_RESULTS = "test_results"
    LOG = "log"
    SOURCE_FILE = "source_file"
    DIFF = "diff"
    DOCUMENT = "document"
    URL = "url"
    HTTP_CHECK = "http_check"
    COMMIT = "commit"
    IMAGE = "image"


class Category(StrEnum):
    """What sort of thing is being claimed, which decides the evidence that can prove it."""

    CODE = "code"
    TESTS = "tests"
    PUSH = "push"
    DEPLOY = "deploy"
    API = "api"
    MIGRATION = "migration"
    DOCS = "docs"


class EvidenceState(StrEnum):
    VERIFIED = "verified"
    PARTIAL = "partially_verified"
    UNVERIFIED = "unverified"
    CONTRADICTED = "contradicted"


class CriterionStatus(StrEnum):
    PASSED = "passed"
    PARTIAL = "partial"
    FAILED = "failed"
    UNVERIFIED = "unverified"


class Status(StrEnum):
    COMPLETED = "completed"
    COMPLETED_WITH_ERRORS = "completed_with_errors"
    PARTIAL = "partially_completed"
    FAILED = "failed"
    FALSE_COMPLETION = "false_completion"
    NEEDS_REVIEW = "needs_human_review"


class Risk(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class UrlProbe(BaseModel):
    """What this server saw when it opened a URL itself."""

    ok: bool
    status_code: int | None = None
    detail: str


class EvidenceInput(BaseModel):
    id: str
    kind: EvidenceKind
    name: str
    content: str = ""
    url: str | None = None
    probe: UrlProbe | None = None


class CriterionInput(BaseModel):
    id: str
    text: str
    weight: int = Field(default=1, ge=1, le=5)


class VerificationInput(BaseModel):
    task_id: str
    title: str
    description: str
    expected_outcome: str = ""
    criteria: list[CriterionInput]
    agent_name: str = ""
    agent_response: str = ""
    evidence: list[EvidenceInput]


class CriterionResult(BaseModel):
    id: str
    text: str
    weight: int
    status: CriterionStatus
    evidence_state: EvidenceState
    required_evidence: list[Category]
    evidence_ids: list[str]
    reason: str


class ClaimResult(BaseModel):
    text: str
    categories: list[Category]
    state: EvidenceState
    evidence_ids: list[str]
    reason: str


class EvidenceSummary(BaseModel):
    id: str
    kind: EvidenceKind
    name: str
    supports: list[Category]
    contradicts: list[Category]
    observed: bool = Field(description="True when this server checked it, false when someone submitted it")
    detail: str
    problems: list[str]


class RiskAssessment(BaseModel):
    level: Risk
    reasons: list[str]


class AiOpinion(BaseModel):
    criterion_id: str
    opinion: str
    reason: str


class AiReview(BaseModel):
    status: str = Field(description="not_configured, completed, unavailable or rejected")
    model: str | None = None
    opinions: list[AiOpinion] = []
    contradictions: list[str] = []
    missing: list[str] = []
    detail: str = ""


class Report(BaseModel):
    task_id: str
    title: str
    original_task: str
    expected_outcome: str
    agent_name: str
    agent_response: str
    status: Status
    completion_score: int = Field(ge=0, le=100)
    summary: str
    criteria: list[CriterionResult]
    passed_criteria: list[str]
    failed_criteria: list[str]
    missing_requirements: list[str]
    claims: list[ClaimResult]
    contradictions: list[str]
    evidence: list[EvidenceSummary]
    risk: RiskAssessment
    next_actions: list[str]
    ai_review: AiReview
    verified_at: datetime
