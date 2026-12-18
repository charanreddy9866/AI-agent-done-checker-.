from collections import Counter
from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Request
from sqlalchemy import delete, func, select

from ..deps import Admin, Config, CurrentUser, Db, audit
from ..engine.types import Status
from ..models import AuditEvent, Task, User, UserSession, Verification, utcnow
from ..schemas import AuditOut, Dashboard, RecentVerification, TrendPoint, UserOut, UserUpdate

router = APIRouter()
_TREND_DAYS = 14
_COMPLETE = {Status.COMPLETED, Status.COMPLETED_WITH_ERRORS}


@router.get("/dashboard", tags=["Dashboard"])
def dashboard(user: CurrentUser, db: Db) -> Dashboard:
    grouped = db.execute(
        select(Task.latest_status, func.count()).where(Task.owner_id == user.id).group_by(Task.latest_status)
    )
    counts = {row[0]: row[1] for row in grouped}
    unverified = (
        db.scalar(select(func.sum(Task.latest_unverified_claims)).where(Task.owner_id == user.id)) or 0
    )
    recent = db.execute(
        select(Verification, Task.title)
        .join(Task, Task.id == Verification.task_id)
        .where(Task.owner_id == user.id)
        .order_by(Verification.created_at.desc())
        .limit(8)
    )

    today = utcnow().date()
    days = [today - timedelta(days=offset) for offset in reversed(range(_TREND_DAYS))]
    rows = db.execute(
        select(Verification.created_at, Verification.status)
        .join(Task, Task.id == Verification.task_id)
        .where(Task.owner_id == user.id, Verification.created_at >= utcnow() - timedelta(days=_TREND_DAYS))
    )
    per_day = Counter((created.date(), status in _COMPLETE) for created, status in rows)

    total = sum(counts.values())
    return Dashboard(
        total_tasks=total,
        evaluated=total - counts.get(None, 0),
        completed=sum(counts.get(status, 0) for status in _COMPLETE),
        partial=counts.get(Status.PARTIAL, 0),
        failed=counts.get(Status.FAILED, 0) + counts.get(Status.FALSE_COMPLETION, 0),
        needs_review=counts.get(Status.NEEDS_REVIEW, 0),
        unverified_claims=unverified,
        recent=[
            RecentVerification(
                id=v.id,
                task_id=v.task_id,
                status=Status(v.status),
                score=v.score,
                created_at=v.created_at,
                title=title,
            )
            for v, title in recent
        ],
        trend=[
            TrendPoint(day=day.isoformat(), completed=per_day[(day, True)], other=per_day[(day, False)])
            for day in days
        ],
    )


@router.get("/admin/users", tags=["Administration"])
def list_users(
    _admin: Admin,
    db: Db,
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[UserOut]:
    rows = db.scalars(select(User).order_by(User.created_at, User.id).limit(limit).offset(offset))
    return [UserOut.model_validate(row) for row in rows]


@router.patch("/admin/users/{user_id}", tags=["Administration"])
def update_user(
    user_id: str, body: UserUpdate, request: Request, actor: Admin, db: Db, settings: Config
) -> UserOut:
    """Changes a role or disables an account. Administrators cannot lock themselves out."""
    if user_id == actor.id:
        raise HTTPException(409, "You cannot change your own account here.")
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(404, "User not found.")
    if body.role is not None:
        user.role = body.role
    if body.is_active is not None:
        user.is_active = body.is_active
        if not body.is_active:
            db.execute(delete(UserSession).where(UserSession.user_id == user.id))
    audit(db, request, settings, "user.update", actor, user.id)
    db.commit()
    return UserOut.model_validate(user)


@router.get("/admin/audit", tags=["Administration"])
def list_audit(_admin: Admin, db: Db, limit: Annotated[int, Query(ge=1, le=200)] = 100) -> list[AuditOut]:
    rows = db.scalars(select(AuditEvent).order_by(AuditEvent.created_at.desc()).limit(limit))
    return [AuditOut.model_validate(row) for row in rows]
