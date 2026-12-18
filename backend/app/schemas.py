"""Request and response shapes for the REST API."""

from datetime import datetime
from typing import Annotated, Literal
from urllib.parse import urlsplit

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints

from .engine.types import EvidenceKind, Report, Status


def _storable(value: str) -> str:
    if "\x00" in value:
        raise ValueError("must not contain null characters")
    return value


def _email(value: str) -> str:
    local, _, domain = value.partition("@")
    if not local or "." not in domain or domain.startswith(".") or domain.endswith(".") or "@" in domain:
        raise ValueError("must be a valid email address")
    if any(ch.isspace() or not ch.isprintable() for ch in value):
        raise ValueError("must be a valid email address")
    return value.lower()


def _web_url(value: str) -> str:
    parts = urlsplit(value)
    if parts.scheme != "https" or not parts.hostname:
        raise ValueError("must be a full https:// URL")
    if parts.username or parts.password:
        raise ValueError("must not contain a username or password")
    return value


Email = Annotated[str, StringConstraints(strip_whitespace=True, max_length=254), AfterValidator(_email)]
Password = Annotated[str, StringConstraints(min_length=12, max_length=128), AfterValidator(_storable)]
Short = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200), AfterValidator(_storable)
]
AgentName = Annotated[str, StringConstraints(strip_whitespace=True, max_length=80), AfterValidator(_storable)]
CriterionText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=3, max_length=500), AfterValidator(_storable)
]
Body = Annotated[str, StringConstraints(max_length=50_000), AfterValidator(_storable)]
RequiredBody = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50_000), AfterValidator(_storable)
]
Content = Annotated[str, StringConstraints(min_length=1, max_length=1_000_000), AfterValidator(_storable)]
WebUrl = Annotated[
    str,
    StringConstraints(strip_whitespace=True, max_length=2_000),
    AfterValidator(_storable),
    AfterValidator(_web_url),
]
Role = Literal["admin", "member", "viewer"]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Credentials(Strict):
    email: Email
    password: Password


class Login(Strict):
    email: Annotated[
        str,
        StringConstraints(strip_whitespace=True, to_lower=True, max_length=254),
        AfterValidator(_storable),
    ]
    password: Annotated[str, StringConstraints(max_length=128)]


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    email: str
    role: Role
    is_active: bool
    created_at: datetime


class SessionOut(BaseModel):
    user: UserOut
    csrf_token: str


class UserUpdate(Strict):
    role: Role | None = None
    is_active: bool | None = None


class TokenCreate(Strict):
    name: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80), AfterValidator(_storable)
    ]


class TokenOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    created_at: datetime
    last_used_at: datetime | None


class TokenCreated(TokenOut):
    token: str = Field(description="Shown once. Only a hash is stored.")


class CriterionIn(Strict):
    text: CriterionText
    weight: int = Field(default=1, ge=1, le=5)


class CriterionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    text: str
    weight: int


Criteria = Annotated[list[CriterionIn], Field(max_length=50)]


class TaskCreate(Strict):
    title: Short
    description: RequiredBody
    expected_outcome: Body = ""
    criteria: Criteria = []


class TaskUpdate(Strict):
    title: Short | None = None
    description: RequiredBody | None = None
    expected_outcome: Body | None = None
    criteria: Criteria | None = None


class AgentResult(Strict):
    agent_name: AgentName = ""
    agent_response: Body


class EvidenceCreate(Strict):
    kind: EvidenceKind
    name: Short
    content: Content


class UrlEvidenceCreate(Strict):
    name: Short
    url: WebUrl


class EvidenceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    kind: EvidenceKind
    name: str
    url: str | None
    content_type: str
    size: int
    sha256: str
    created_at: datetime


class TaskSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    agent_name: str
    latest_status: Status | None
    latest_score: int | None
    changed_since_verified: bool
    created_at: datetime
    updated_at: datetime


class TaskOut(TaskSummary):
    description: str
    expected_outcome: str
    agent_response: str
    criteria: list[CriterionOut]
    evidence: list[EvidenceOut]


class TaskPage(BaseModel):
    items: list[TaskSummary]
    total: int
    page: int
    page_size: int


class VerificationSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    task_id: str
    status: Status
    score: int
    created_at: datetime


class VerificationOut(VerificationSummary):
    report: Report


class SuggestRequest(Strict):
    description: RequiredBody
    expected_outcome: Body = ""


class SuggestedCriteria(BaseModel):
    source: Literal["rules", "ai"]
    criteria: list[str]


class TrendPoint(BaseModel):
    day: str
    completed: int
    other: int


class RecentVerification(VerificationSummary):
    title: str


class Dashboard(BaseModel):
    total_tasks: int
    evaluated: int
    completed: int
    partial: int
    failed: int
    needs_review: int
    unverified_claims: int
    recent: list[RecentVerification]
    trend: list[TrendPoint]


class AuditOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    actor_id: str | None
    action: str
    target: str
    ip: str
    created_at: datetime
