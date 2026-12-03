import uuid
from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.dependencies.auth import get_current_user
from app.models import User
from app.schemas.activity import AuditEvent, TimelineEvent
from app.schemas.common import ApiResponse, PaginatedData, ok
from app.services import activity_service

router = APIRouter(tags=["Activity & Audit"])

ERROR_RESPONSES = {
    401: {"description": "Missing, invalid or expired token"},
    403: {"description": "Denied by PBAC policy"},
    404: {"description": "Project not found"},
}


@router.get(
    "/projects/{project_id}/activity",
    response_model=ApiResponse[PaginatedData[TimelineEvent]],
    responses=ERROR_RESPONSES,
    summary="Project activity timeline, newest first (policy: project:view)",
)
def project_activity(
    project_id: uuid.UUID,
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return ok(activity_service.list_project_activity(db, current_user, project_id, page, limit))


@router.get(
    "/projects/{project_id}/audit-log",
    response_model=ApiResponse[PaginatedData[AuditEvent]],
    responses=ERROR_RESPONSES,
    summary="Full audit log for a project, including denied attempts (policy: project:view_audit)",
)
def project_audit_log(
    project_id: uuid.UUID,
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    event_type: str | None = Query(default=None, max_length=50, examples=["access.denied"]),
    outcome: Literal["success", "denied", "failure"] | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return ok(
        activity_service.list_project_audit(
            db, current_user, project_id, page, limit, event_type, outcome
        )
    )


@router.get(
    "/audit/me",
    response_model=ApiResponse[PaginatedData[AuditEvent]],
    summary="The caller's own security history: sign-ins, failures, token refreshes, denials",
)
def my_security_events(
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return ok(activity_service.list_my_security_events(db, current_user, page, limit))
