import hashlib
from typing import Annotated, Literal
from urllib.parse import quote

from fastapi import APIRouter, File, Form, HTTPException, Query, Request, Response, UploadFile
from sqlalchemy import func, select
from sqlalchemy.orm import Session, undefer

from ..ai.provider import ProviderError
from ..ai.reviewer import suggest_criteria
from ..config import Settings
from ..deps import Config, CurrentUser, Db, Provider, Writer, audit
from ..engine.criteria import extract_criteria
from ..engine.types import EvidenceKind, Report, Status
from ..models import Criterion, Evidence, Task, User, Verification
from ..report_pdf import build_pdf
from ..schemas import (
    AgentResult,
    CriterionIn,
    EvidenceCreate,
    EvidenceOut,
    SuggestedCriteria,
    SuggestRequest,
    TaskCreate,
    TaskOut,
    TaskPage,
    TaskSummary,
    TaskUpdate,
    UrlEvidenceCreate,
    VerificationOut,
    VerificationSummary,
)
from ..service import run_verification
from ..uploads import InvalidUpload, check_upload, clean_name

router = APIRouter()


def _own_task(db: Session, user: User, task_id: str) -> Task:
    """Someone else's task looks exactly like one that does not exist."""
    task = db.get(Task, task_id)
    if task is None or task.owner_id != user.id:
        raise HTTPException(404, "Task not found.")
    return task


def _own_verification(db: Session, user: User, verification_id: str) -> Verification:
    record = db.get(Verification, verification_id)
    if record is None:
        raise HTTPException(404, "Report not found.")
    task = db.get(Task, record.task_id)
    if task is None or task.owner_id != user.id:
        raise HTTPException(404, "Report not found.")
    return record


def _criteria(items: list[CriterionIn]) -> list[Criterion]:
    return [Criterion(position=i, text=item.text, weight=item.weight) for i, item in enumerate(items)]


@router.post("/criteria/suggest", tags=["Tasks"])
def suggest(body: SuggestRequest, _user: Writer, provider: Provider) -> SuggestedCriteria:
    """Suggests acceptance criteria. Nothing is saved until the user accepts them."""
    if provider is not None:
        try:
            if criteria := suggest_criteria(provider, body.description, body.expected_outcome):
                return SuggestedCriteria(source="ai", criteria=criteria)
        except ProviderError:
            pass  # The rules below always work, so an AI outage must not block the user.
    return SuggestedCriteria(
        source="rules", criteria=extract_criteria(f"{body.description}\n{body.expected_outcome}")
    )


@router.get("/tasks", tags=["Tasks"])
def list_tasks(
    user: CurrentUser,
    db: Db,
    status: Status | None = None,
    q: Annotated[str, Query(max_length=100)] = "",
    page: Annotated[int, Query(ge=1, le=10_000)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> TaskPage:
    where = [Task.owner_id == user.id]
    if status is not None:
        where.append(Task.latest_status == status.value)
    if term := q.replace("\x00", "").strip():
        where.append(Task.title.icontains(term, autoescape=True))
    total = db.scalar(select(func.count()).select_from(Task).where(*where)) or 0
    rows = db.scalars(
        select(Task)
        .where(*where)
        .order_by(Task.updated_at.desc(), Task.id)
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    return TaskPage(
        items=[TaskSummary.model_validate(row) for row in rows], total=total, page=page, page_size=page_size
    )


@router.post("/tasks", status_code=201, tags=["Tasks"])
def create_task(body: TaskCreate, request: Request, user: Writer, db: Db, settings: Config) -> TaskOut:
    count = db.scalar(select(func.count()).select_from(Task).where(Task.owner_id == user.id)) or 0
    if count >= settings.max_tasks_per_user:
        raise HTTPException(409, f"You can have up to {settings.max_tasks_per_user} tasks. Delete one first.")
    task = Task(
        owner_id=user.id,
        title=body.title,
        description=body.description,
        expected_outcome=body.expected_outcome,
        criteria=_criteria(body.criteria),
        evidence=[],
    )
    db.add(task)
    db.flush()
    audit(db, request, settings, "task.create", user, task.id)
    db.commit()
    return TaskOut.model_validate(task)


@router.get("/tasks/{task_id}", tags=["Tasks"])
def get_task(task_id: str, user: CurrentUser, db: Db) -> TaskOut:
    return TaskOut.model_validate(_own_task(db, user, task_id))


@router.patch("/tasks/{task_id}", tags=["Tasks"])
def update_task(
    task_id: str, body: TaskUpdate, request: Request, user: Writer, db: Db, settings: Config
) -> TaskOut:
    """Changes only the fields that are sent. Sending criteria replaces the whole list."""
    task = _own_task(db, user, task_id)
    if body.title is not None:
        task.title = body.title
    if body.description is not None:
        task.description = body.description
    if body.expected_outcome is not None:
        task.expected_outcome = body.expected_outcome
    if body.criteria is not None:
        task.criteria = _criteria(body.criteria)
    task.touch()
    audit(db, request, settings, "task.update", user, task.id)
    db.commit()
    return TaskOut.model_validate(task)


@router.delete("/tasks/{task_id}", status_code=204, tags=["Tasks"])
def delete_task(task_id: str, request: Request, user: Writer, db: Db, settings: Config) -> None:
    """Deletes the task with its evidence and reports."""
    db.delete(_own_task(db, user, task_id))
    audit(db, request, settings, "task.delete", user, task_id)
    db.commit()


@router.put("/tasks/{task_id}/result", tags=["Agent results"])
def submit_result(
    task_id: str, body: AgentResult, request: Request, user: Writer, db: Db, settings: Config
) -> TaskOut:
    task = _own_task(db, user, task_id)
    task.agent_name = body.agent_name
    task.agent_response = body.agent_response
    task.touch()
    audit(db, request, settings, "task.result", user, task.id)
    db.commit()
    return TaskOut.model_validate(task)


def _add_evidence(
    db: Session, request: Request, settings: Settings, user: User, task: Task, record: Evidence
) -> EvidenceOut:
    count = db.scalar(select(func.count()).select_from(Evidence).where(Evidence.task_id == task.id)) or 0
    if count >= settings.max_evidence_per_task:
        raise HTTPException(
            409, f"A task can have up to {settings.max_evidence_per_task} pieces of evidence."
        )
    record.task_id = task.id
    db.add(record)
    db.flush()
    task.touch()
    audit(db, request, settings, "evidence.add", user, record.id)
    db.commit()
    return EvidenceOut.model_validate(record)


def _file_record(kind: EvidenceKind, name: str, content_type: str, data: bytes) -> Evidence:
    return Evidence(
        kind=kind.value,
        name=name,
        content_type=content_type,
        content=data,
        size=len(data),
        sha256=hashlib.sha256(data).hexdigest(),
    )


@router.post("/tasks/{task_id}/evidence", status_code=201, tags=["Evidence"])
def add_evidence(
    task_id: str, body: EvidenceCreate, request: Request, user: Writer, db: Db, settings: Config
) -> EvidenceOut:
    """Adds evidence as text, for example test output or a diff."""
    task = _own_task(db, user, task_id)
    if body.kind in (EvidenceKind.IMAGE, EvidenceKind.URL):
        raise HTTPException(422, "Upload images as files and add URLs with the URL endpoint.")
    data = body.content.encode()
    if len(data) > settings.max_upload_bytes:
        raise HTTPException(413, f"Evidence can be up to {settings.max_upload_bytes} bytes.")
    try:
        name = clean_name(body.name)
    except InvalidUpload as error:
        raise HTTPException(422, str(error)) from None
    return _add_evidence(db, request, settings, user, task, _file_record(body.kind, name, "text/plain", data))


@router.post("/tasks/{task_id}/evidence/url", status_code=201, tags=["Evidence"])
def add_url(
    task_id: str, body: UrlEvidenceCreate, request: Request, user: Writer, db: Db, settings: Config
) -> EvidenceOut:
    """Adds a public https URL. The server opens it during verification."""
    task = _own_task(db, user, task_id)
    record = Evidence(kind=EvidenceKind.URL.value, name=body.name, url=body.url, content=b"")
    return _add_evidence(db, request, settings, user, task, record)


@router.post("/tasks/{task_id}/evidence/upload", status_code=201, tags=["Evidence"])
def upload_evidence(
    task_id: str,
    request: Request,
    user: Writer,
    db: Db,
    settings: Config,
    kind: Annotated[EvidenceKind, Form()],
    file: Annotated[UploadFile, File()],
) -> EvidenceOut:
    task = _own_task(db, user, task_id)
    data = file.file.read(settings.max_upload_bytes + 1)
    if len(data) > settings.max_upload_bytes:
        raise HTTPException(413, f"Files can be up to {settings.max_upload_bytes} bytes.")
    try:
        name, content_type = check_upload(file.filename or "", data, kind)
    except InvalidUpload as error:
        raise HTTPException(422, str(error)) from None
    return _add_evidence(db, request, settings, user, task, _file_record(kind, name, content_type, data))


def _own_evidence(
    db: Session, user: User, task_id: str, evidence_id: str, *, content: bool = False
) -> Evidence:
    _own_task(db, user, task_id)
    options = [undefer(Evidence.content)] if content else []
    record = db.get(Evidence, evidence_id, options=options)
    if record is None or record.task_id != task_id:
        raise HTTPException(404, "Evidence not found.")
    return record


@router.get("/tasks/{task_id}/evidence/{evidence_id}/content", tags=["Evidence"])
def download_evidence(task_id: str, evidence_id: str, user: CurrentUser, db: Db) -> Response:
    """Always a download, never shown as a page, so uploaded HTML cannot run."""
    record = _own_evidence(db, user, task_id, evidence_id, content=True)
    if record.kind == EvidenceKind.URL:
        raise HTTPException(404, "This evidence is a URL and has no file.")
    filename = quote(record.name.rsplit("/", 1)[-1])
    media_type = (
        record.content_type if record.content_type.startswith("image/") else "text/plain; charset=utf-8"
    )
    return Response(
        record.content,
        media_type=media_type,
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{filename}"},
    )


@router.delete("/tasks/{task_id}/evidence/{evidence_id}", status_code=204, tags=["Evidence"])
def delete_evidence(
    task_id: str, evidence_id: str, request: Request, user: Writer, db: Db, settings: Config
) -> None:
    db.delete(_own_evidence(db, user, task_id, evidence_id))
    _own_task(db, user, task_id).touch()
    audit(db, request, settings, "evidence.delete", user, evidence_id)
    db.commit()


@router.post("/tasks/{task_id}/verify", status_code=201, tags=["Verification"])
def verify_task(
    task_id: str, request: Request, user: Writer, db: Db, settings: Config, provider: Provider
) -> VerificationOut:
    """Runs the verification and stores a new report."""
    task = _own_task(db, user, task_id)
    record = run_verification(db, task, settings, provider)
    audit(db, request, settings, "task.verify", user, task.id)
    db.commit()
    return VerificationOut.model_validate(record)


@router.get("/tasks/{task_id}/verifications", tags=["Verification"])
def list_verifications(task_id: str, user: CurrentUser, db: Db) -> list[VerificationSummary]:
    """The history of a task, newest first."""
    _own_task(db, user, task_id)
    rows = db.scalars(
        select(Verification).where(Verification.task_id == task_id).order_by(Verification.created_at.desc())
    )
    return [VerificationSummary.model_validate(row) for row in rows]


@router.get("/verifications/{verification_id}", tags=["Verification"])
def get_verification(verification_id: str, user: CurrentUser, db: Db) -> VerificationOut:
    return VerificationOut.model_validate(_own_verification(db, user, verification_id))


@router.get("/verifications/{verification_id}/export", tags=["Verification"])
def export_verification(
    verification_id: str,
    user: CurrentUser,
    db: Db,
    format: Annotated[Literal["json", "pdf"], Query()] = "json",
) -> Response:
    record = _own_verification(db, user, verification_id)
    report = Report.model_validate(record.report)
    headers = {"Content-Disposition": f'attachment; filename="verification-{record.id}.{format}"'}
    if format == "pdf":
        return Response(build_pdf(report, record.id), media_type="application/pdf", headers=headers)
    return Response(report.model_dump_json(indent=2), media_type="application/json", headers=headers)
