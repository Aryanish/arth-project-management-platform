"""Read side of the event log: the project timeline, the project audit log, and a user's
own security history."""

import math
import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.authorization import Action
from app.authorization.resource_loader import project_resource
from app.models import ActivityEvent, User
from app.schemas.activity import AuditEvent, TimelineEvent
from app.schemas.common import PaginatedData
from app.schemas.user import UserSummary
from app.services.activity_recorder import CATEGORY_ACTIVITY, CATEGORY_AUDIT, enforce_audited
from app.services.project_service import get_project_or_404


def _quoted(title: str | None) -> str:
    return f"“{title}”" if title else "a task"


def describe(event: ActivityEvent) -> str:
    """A human-readable one-line summary, generated from the stored event details."""
    d = event.details or {}
    who = event.actor.name if event.actor else "Someone"
    title = _quoted(d.get("task_title"))

    match event.event_type:
        case "project.created":
            return f"{who} created the project “{d.get('project_name', '')}”"
        case "project.updated":
            renamed = d.get("previous_name")
            suffix = f" (renamed from “{renamed}”)" if renamed else ""
            return f"{who} updated the project details{suffix}"
        case "project.deleted":
            return f"{who} deleted the project “{d.get('project_name', '')}”"
        case "member.added":
            return f"{who} added {d.get('member_name', 'a user')} to the project"
        case "member.removed":
            count = d.get("unassigned_tasks", 0)
            suffix = (
                f" and unassigned {count} open task{'s' if count != 1 else ''}" if count else ""
            )
            return f"{who} removed {d.get('member_name', 'a user')} from the project{suffix}"
        case "task.created":
            return f"{who} created the task {title}"
        case "task.updated":
            fields = ", ".join(d.get("fields", []))
            renamed = d.get("previous_title")
            suffix = f" (renamed from “{renamed}”)" if renamed else ""
            return f"{who} edited {title}{suffix}" + (f": {fields}" if fields else "")
        case "task.assigned":
            return f"{who} assigned {title} to {d.get('assignee_name', 'a member')}"
        case "task.unassigned":
            if d.get("reason") == "member_removed":
                return f"{title} was unassigned because {d.get('previous_assignee_name')} left"
            return f"{who} unassigned {title}"
        case "task.status_changed":
            return f"{who} moved {title} from {d.get('from')} to {d.get('to')}"
        case "task.deleted":
            return f"{who} deleted the task {title}"
        case "access.denied":
            return f"{who} was denied “{d.get('action')}”: {d.get('reason')}"
        case "auth.registered":
            return f"{who} registered an account"
        case "auth.login":
            return f"{who} signed in"
        case "auth.login_failed":
            return f"Failed sign-in attempt for {d.get('email', 'an unknown account')}"
        case "auth.logout":
            return f"{who} signed out"
        case "auth.token_refreshed":
            return f"{who}'s session was renewed"
        case "auth.refresh_rejected":
            return f"A session renewal was rejected ({d.get('reason', 'invalid token')})"
        case "auth.refresh_reuse_detected":
            return f"{who}'s session was revoked after a refresh token was reused"
        case _:
            return f"{who}: {event.event_type}"


def _actor(event: ActivityEvent) -> UserSummary | None:
    return UserSummary.model_validate(event.actor) if event.actor else None


def _to_timeline(event: ActivityEvent) -> TimelineEvent:
    return TimelineEvent(
        id=event.id,
        event_type=event.event_type,
        created_at=event.created_at,
        actor=_actor(event),
        target_type=event.target_type,
        target_id=event.target_id,
        message=describe(event),
        details=event.details or {},
    )


def _to_audit(event: ActivityEvent) -> AuditEvent:
    return AuditEvent(
        **_to_timeline(event).model_dump(),
        category=event.category,
        outcome=event.outcome,
        project_id=event.project_id,
        request_id=event.request_id,
        ip_address=event.ip_address,
    )


def _paginate(db: Session, conditions: list, page: int, limit: int, convert) -> PaginatedData:
    total = db.scalar(select(func.count(ActivityEvent.id)).where(*conditions)) or 0
    stmt = (
        select(ActivityEvent)
        .where(*conditions)
        .options(selectinload(ActivityEvent.actor))
        .order_by(ActivityEvent.created_at.desc(), ActivityEvent.id.desc())
        .offset((page - 1) * limit)
        .limit(limit)
    )
    return PaginatedData(
        items=[convert(event) for event in db.scalars(stmt).all()],
        page=page,
        limit=limit,
        total=total,
        total_pages=math.ceil(total / limit) if total else 0,
    )


def list_project_activity(
    db: Session, user: User, project_id: uuid.UUID, page: int, limit: int
) -> PaginatedData[TimelineEvent]:
    project = get_project_or_404(db, project_id)
    enforce_audited(db, user, Action.PROJECT_VIEW, project_resource(db, project))
    conditions = [
        ActivityEvent.project_id == project.id,
        ActivityEvent.category == CATEGORY_ACTIVITY,
    ]
    return _paginate(db, conditions, page, limit, _to_timeline)


def list_project_audit(
    db: Session,
    user: User,
    project_id: uuid.UUID,
    page: int,
    limit: int,
    event_type: str | None = None,
    outcome: str | None = None,
) -> PaginatedData[AuditEvent]:
    project = get_project_or_404(db, project_id)
    enforce_audited(db, user, Action.PROJECT_VIEW_AUDIT, project_resource(db, project))
    conditions = [ActivityEvent.project_id == project.id]
    if event_type:
        conditions.append(ActivityEvent.event_type == event_type)
    if outcome:
        conditions.append(ActivityEvent.outcome == outcome)
    return _paginate(db, conditions, page, limit, _to_audit)


def list_my_security_events(
    db: Session, user: User, page: int, limit: int
) -> PaginatedData[AuditEvent]:
    """The caller's own security history. Scoped by actor, so no policy lookup is needed:
    a user can only ever see rows that record their own actions."""
    conditions = [ActivityEvent.actor_id == user.id, ActivityEvent.category == CATEGORY_AUDIT]
    return _paginate(db, conditions, page, limit, _to_audit)
