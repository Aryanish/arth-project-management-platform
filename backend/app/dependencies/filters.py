import uuid
from datetime import date
from typing import Literal

from fastapi import Depends, Query

from app.core.exceptions import UnprocessableError
from app.dependencies.auth import get_current_user
from app.models import TaskPriority, TaskStatus, User
from app.schemas.task import SortOrder, TaskSortField
from app.services.task_service import TaskFilters


def task_filters(
    search: str | None = Query(
        default=None, max_length=100, description="Case-insensitive match on title or description"
    ),
    status: TaskStatus | None = Query(default=None, description="Todo, In Progress or Completed"),
    priority: TaskPriority | None = Query(default=None, description="Low, Medium or High"),
    project_filter: uuid.UUID | None = Query(
        default=None, alias="project_id", description="Only tasks from this project"
    ),
    assignee: Literal["me"] | uuid.UUID | None = Query(
        default=None, description="'me' or a user ID"
    ),
    due_from: date | None = Query(default=None, description="Due on or after this date"),
    due_to: date | None = Query(default=None, description="Due on or before this date"),
    has_due_date: bool | None = Query(
        default=None, description="true: only scheduled tasks; false: only tasks without a due date"
    ),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=10, ge=1, le=100),
    sort_by: TaskSortField = Query(default=TaskSortField.CREATED_AT),
    order: SortOrder = Query(default=SortOrder.DESC),
    current_user: User = Depends(get_current_user),
) -> TaskFilters:
    if due_from and due_to and due_to < due_from:
        raise UnprocessableError(
            "Validation failed",
            errors=[{"field": "due_to", "message": "due_to must not be before due_from"}],
        )
    assignee_id = current_user.id if assignee == "me" else assignee
    return TaskFilters(
        search=search,
        status=status,
        priority=priority,
        project_id=project_filter,
        assignee_id=assignee_id,
        due_from=due_from,
        due_to=due_to,
        has_due_date=has_due_date,
        page=page,
        limit=limit,
        sort_by=sort_by,
        order=order,
    )
