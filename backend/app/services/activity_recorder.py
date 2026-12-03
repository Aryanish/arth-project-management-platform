"""Writes activity and audit events.

`record()` only adds the row to the session. Callers record inside the same transaction
as the change it describes, so an event exists if and only if the change was committed.
The one exception is `enforce_audited()`: a denied request rolls nothing back (the denial
happens before any change), so it commits its audit row immediately and then re-raises.
"""

import enum
import logging
import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.authorization import Action, enforce
from app.authorization.authorization_errors import AuthorizationError, PolicyValidationError
from app.authorization.resources import Resource, TaskResource
from app.core.request_context import current_request_context
from app.models import ActivityEvent, User

logger = logging.getLogger("app.audit")


class EventType(str, enum.Enum):
    # Project timeline (category "activity")
    PROJECT_CREATED = "project.created"
    PROJECT_UPDATED = "project.updated"
    MEMBER_ADDED = "member.added"
    MEMBER_REMOVED = "member.removed"
    TASK_CREATED = "task.created"
    TASK_UPDATED = "task.updated"
    TASK_ASSIGNED = "task.assigned"
    TASK_UNASSIGNED = "task.unassigned"
    TASK_STATUS_CHANGED = "task.status_changed"
    TASK_DELETED = "task.deleted"

    # Security / audit only (category "audit")
    PROJECT_DELETED = "project.deleted"
    ACCESS_DENIED = "access.denied"
    AUTH_REGISTERED = "auth.registered"
    AUTH_LOGIN = "auth.login"
    AUTH_LOGIN_FAILED = "auth.login_failed"
    AUTH_LOGOUT = "auth.logout"
    AUTH_TOKEN_REFRESHED = "auth.token_refreshed"
    AUTH_REFRESH_REJECTED = "auth.refresh_rejected"
    AUTH_REFRESH_REUSE_DETECTED = "auth.refresh_reuse_detected"


TIMELINE_EVENT_TYPES = frozenset(
    {
        EventType.PROJECT_CREATED,
        EventType.PROJECT_UPDATED,
        EventType.MEMBER_ADDED,
        EventType.MEMBER_REMOVED,
        EventType.TASK_CREATED,
        EventType.TASK_UPDATED,
        EventType.TASK_ASSIGNED,
        EventType.TASK_UNASSIGNED,
        EventType.TASK_STATUS_CHANGED,
        EventType.TASK_DELETED,
    }
)

CATEGORY_ACTIVITY = "activity"
CATEGORY_AUDIT = "audit"

OUTCOME_SUCCESS = "success"
OUTCOME_DENIED = "denied"
OUTCOME_FAILURE = "failure"


def record(
    db: Session,
    event_type: EventType,
    *,
    actor_id: uuid.UUID | None,
    project_id: uuid.UUID | None = None,
    target_type: str | None = None,
    target_id: uuid.UUID | None = None,
    details: dict[str, Any] | None = None,
    outcome: str = OUTCOME_SUCCESS,
) -> ActivityEvent:
    context = current_request_context()
    event = ActivityEvent(
        category=CATEGORY_ACTIVITY if event_type in TIMELINE_EVENT_TYPES else CATEGORY_AUDIT,
        event_type=event_type.value,
        outcome=outcome,
        actor_id=actor_id,
        project_id=project_id,
        target_type=target_type,
        target_id=target_id,
        details=details or {},
        request_id=context.request_id,
        ip_address=context.ip_address,
    )
    db.add(event)
    logger.info(
        "audit event=%s outcome=%s actor=%s project=%s target=%s:%s request_id=%s",
        event.event_type,
        outcome,
        actor_id,
        project_id,
        target_type,
        target_id,
        context.request_id,
    )
    return event


def enforce_audited(db: Session, user: User, action: Action, resource: Resource):
    """`authorization.enforce` that also persists a denied decision as an audit event."""
    try:
        return enforce(user, action, resource)
    except (AuthorizationError, PolicyValidationError) as exc:
        project_id = resource.project.id if isinstance(resource, TaskResource) else resource.id
        record(
            db,
            EventType.ACCESS_DENIED,
            actor_id=user.id,
            project_id=project_id,
            target_type=resource.resource_type,
            target_id=resource.id,
            outcome=OUTCOME_DENIED,
            details={
                "action": action.value,
                "reason": exc.message,
                "failed_conditions": [e["condition"] for e in exc.errors or []],
                **_extra_failure_details(exc),
            },
        )
        db.commit()
        raise


def _extra_failure_details(exc: AuthorizationError | PolicyValidationError) -> dict[str, Any]:
    for failure in exc.errors or []:
        if "missing_fields" in failure:
            return {"missing_fields": failure["missing_fields"]}
    return {}
