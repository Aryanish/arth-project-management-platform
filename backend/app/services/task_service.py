import logging
import math
import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from typing import Any

from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.authorization import Action, authorize
from app.authorization.resource_loader import (
    project_member_ids_by_project,
    project_resource,
    task_resource,
)
from app.authorization.resources import ProjectResource, TaskResource
from app.authorization.scopes import visible_project_ids
from app.core.exceptions import NotFoundError, UnprocessableError
from app.models import Task, TaskPriority, TaskStatus, User
from app.schemas.common import PaginatedData
from app.schemas.task import (
    SortOrder,
    TaskCreate,
    TaskDetail,
    TaskListItem,
    TaskPermissions,
    TaskRead,
    TaskSortField,
)
from app.services.activity_recorder import EventType, enforce_audited, record
from app.services.project_service import get_project_or_404

logger = logging.getLogger("app.tasks")

NON_NULLABLE_FIELDS = ("title", "priority", "status")


@dataclass
class TaskFilters:
    search: str | None = None
    status: TaskStatus | None = None
    priority: TaskPriority | None = None
    project_id: uuid.UUID | None = None
    assignee_id: uuid.UUID | None = None
    due_from: date | None = None
    due_to: date | None = None
    has_due_date: bool | None = None
    page: int = 1
    limit: int = 10
    sort_by: TaskSortField = TaskSortField.CREATED_AT
    order: SortOrder = SortOrder.DESC


def _with_relations(stmt: Select) -> Select:
    return stmt.options(
        selectinload(Task.project),
        selectinload(Task.creator),
        selectinload(Task.assignee),
    )


def _permissions(user: User, resource: TaskResource) -> TaskPermissions:
    return TaskPermissions(
        can_update=authorize(user, Action.TASK_UPDATE, resource).allowed,
        can_delete=authorize(user, Action.TASK_DELETE, resource).allowed,
        can_complete=authorize(user, Action.TASK_COMPLETE, resource).allowed,
    )


def _to_detail(user: User, task: Task, resource: TaskResource) -> TaskDetail:
    return TaskDetail(
        **TaskRead.model_validate(task).model_dump(), permissions=_permissions(user, resource)
    )


def _ensure_due_date_not_past(due_date: datetime | None) -> None:
    if due_date is not None and due_date.date() < datetime.now(UTC).date():
        raise UnprocessableError(
            "Validation failed",
            errors=[{"field": "due_date", "message": "Due date cannot be in the past"}],
        )


def _ensure_assignee_is_member(assignee_id: uuid.UUID | None, project: ProjectResource) -> None:
    if assignee_id is not None and assignee_id not in project.member_ids:
        raise UnprocessableError(
            "Validation failed",
            errors=[
                {"field": "assignee_id", "message": "Assignee must be a member of the project"}
            ],
        )


def _user_name(db: Session, user_id: uuid.UUID | None) -> str | None:
    if user_id is None:
        return None
    user = db.get(User, user_id)
    return user.name if user else None


def _record_task_event(
    db: Session, event_type: EventType, actor: User, task: Task, **details: Any
) -> None:
    record(
        db,
        event_type,
        actor_id=actor.id,
        project_id=task.project_id,
        target_type="task",
        target_id=task.id,
        details={"task_title": task.title, **details},
    )


def _record_task_changes(
    db: Session, actor: User, task: Task, before: dict[str, Any], previous_title: str
) -> None:
    """Turn the difference between the old and new field values into timeline events."""
    if "status" in before and before["status"] != task.status:
        _record_task_event(
            db,
            EventType.TASK_STATUS_CHANGED,
            actor,
            task,
            **{"from": before["status"].value, "to": task.status.value},
        )

    if "assignee_id" in before and before["assignee_id"] != task.assignee_id:
        previous_name = _user_name(db, before["assignee_id"])
        if task.assignee_id is None:
            _record_task_event(
                db, EventType.TASK_UNASSIGNED, actor, task, previous_assignee_name=previous_name
            )
        else:
            _record_task_event(
                db,
                EventType.TASK_ASSIGNED,
                actor,
                task,
                assignee_id=str(task.assignee_id),
                assignee_name=_user_name(db, task.assignee_id),
                previous_assignee_name=previous_name,
            )

    edited = [
        name
        for name in ("title", "description", "priority", "due_date")
        if name in before and before[name] != getattr(task, name)
    ]
    if edited:
        extra = {"previous_title": previous_title} if "title" in edited else {}
        _record_task_event(db, EventType.TASK_UPDATED, actor, task, fields=edited, **extra)


def get_task_or_404(db: Session, task_id: uuid.UUID) -> Task:
    task = db.scalar(_with_relations(select(Task).where(Task.id == task_id)))
    if task is None:
        raise NotFoundError("Task not found")
    return task


def create_task(db: Session, user: User, project_id: uuid.UUID, data: TaskCreate) -> TaskDetail:
    project = get_project_or_404(db, project_id)
    project_res = project_resource(db, project)
    enforce_audited(db, user, Action.TASK_CREATE, project_res)

    _ensure_assignee_is_member(data.assignee_id, project_res)
    _ensure_due_date_not_past(data.due_date)

    task = Task(
        project_id=project.id,
        title=data.title,
        description=data.description,
        assignee_id=data.assignee_id,
        priority=data.priority,
        status=TaskStatus.TODO,
        due_date=data.due_date,
        created_by=user.id,
    )
    db.add(task)
    db.flush()
    _record_task_event(db, EventType.TASK_CREATED, user, task, priority=task.priority.value)
    if task.assignee_id is not None:
        _record_task_event(
            db,
            EventType.TASK_ASSIGNED,
            user,
            task,
            assignee_id=str(task.assignee_id),
            assignee_name=_user_name(db, task.assignee_id),
        )
    db.commit()
    task = get_task_or_404(db, task.id)
    logger.info("User %s created task %s in project %s", user.id, task.id, project.id)
    return _to_detail(user, task, task_resource(db, task, project_res))


def get_task(db: Session, user: User, task_id: uuid.UUID) -> TaskDetail:
    task = get_task_or_404(db, task_id)
    resource = task_resource(db, task)
    enforce_audited(db, user, Action.TASK_VIEW, resource)
    return _to_detail(user, task, resource)


def update_task(db: Session, user: User, task_id: uuid.UUID, changes: dict[str, Any]) -> TaskDetail:
    task = get_task_or_404(db, task_id)
    current = task_resource(db, task)
    enforce_audited(db, user, Action.TASK_UPDATE, current)

    null_fields = [
        name for name in NON_NULLABLE_FIELDS if name in changes and changes[name] is None
    ]
    if null_fields:
        raise UnprocessableError(
            "Validation failed",
            errors=[
                {"field": name, "message": "This field cannot be null"} for name in null_fields
            ],
        )
    if "assignee_id" in changes:
        _ensure_assignee_is_member(changes["assignee_id"], current.project)
    if "due_date" in changes and changes["due_date"] != task.due_date:
        _ensure_due_date_not_past(changes["due_date"])

    proposed = current.with_changes(**changes)
    if proposed.status == TaskStatus.COMPLETED:
        enforce_audited(db, user, Action.TASK_COMPLETE, proposed)

    before = {name: getattr(task, name) for name in changes}
    previous_title = task.title
    for field_name, value in changes.items():
        setattr(task, field_name, value)
    _record_task_changes(db, user, task, before, previous_title)
    db.commit()

    task = get_task_or_404(db, task.id)
    if "status" in before and before["status"] != task.status:
        logger.info(
            "User %s moved task %s from %s to %s",
            user.id,
            task.id,
            before["status"].value,
            task.status.value,
        )
    return _to_detail(user, task, task_resource(db, task, current.project))


def delete_task(db: Session, user: User, task_id: uuid.UUID) -> None:
    task = get_task_or_404(db, task_id)
    enforce_audited(db, user, Action.TASK_DELETE, task_resource(db, task))
    _record_task_event(db, EventType.TASK_DELETED, user, task, status=task.status.value)
    db.delete(task)
    db.commit()
    logger.info("User %s deleted task %s", user.id, task_id)


def _escape_like(term: str) -> str:
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def list_tasks(db: Session, user: User, filters: TaskFilters) -> PaginatedData[TaskListItem]:
    conditions = [Task.project_id.in_(visible_project_ids(user.id))]
    if filters.project_id is not None:
        conditions.append(Task.project_id == filters.project_id)
    if filters.status is not None:
        conditions.append(Task.status == filters.status)
    if filters.priority is not None:
        conditions.append(Task.priority == filters.priority)
    if filters.assignee_id is not None:
        conditions.append(Task.assignee_id == filters.assignee_id)
    if filters.due_from is not None:
        conditions.append(Task.due_date >= datetime.combine(filters.due_from, time.min, tzinfo=UTC))
    if filters.due_to is not None:
        end = datetime.combine(filters.due_to + timedelta(days=1), time.min, tzinfo=UTC)
        conditions.append(Task.due_date < end)
    if filters.has_due_date is not None:
        has_date = Task.due_date.is_not(None)
        conditions.append(has_date if filters.has_due_date else ~has_date)
    if filters.search and filters.search.strip():
        pattern = f"%{_escape_like(filters.search.strip())}%"
        conditions.append(
            or_(
                Task.title.ilike(pattern, escape="\\"), Task.description.ilike(pattern, escape="\\")
            )
        )

    total = db.scalar(select(func.count(Task.id)).where(*conditions)) or 0

    sort_column = getattr(Task, filters.sort_by.value)
    ordering = sort_column.asc() if filters.order == SortOrder.ASC else sort_column.desc()
    stmt = (
        _with_relations(select(Task).where(*conditions))
        .order_by(ordering.nulls_last(), Task.id)
        .offset((filters.page - 1) * filters.limit)
        .limit(filters.limit)
    )
    tasks = db.scalars(stmt).all()
    # One membership query for the whole page; every flag still comes from the PBAC engine.
    members = project_member_ids_by_project(db, {task.project_id for task in tasks})
    items = [
        TaskListItem(
            **TaskRead.model_validate(task).model_dump(),
            permissions=_permissions(
                user,
                task_resource(
                    db,
                    task,
                    ProjectResource(
                        id=task.project_id,
                        owner_id=task.project.owner_id,
                        member_ids=members[task.project_id],
                    ),
                ),
            ),
        )
        for task in tasks
    ]
    return PaginatedData[TaskListItem](
        items=items,
        page=filters.page,
        limit=filters.limit,
        total=total,
        total_pages=math.ceil(total / filters.limit) if total else 0,
    )


def list_project_tasks(
    db: Session, user: User, project_id: uuid.UUID, filters: TaskFilters
) -> PaginatedData[TaskListItem]:
    project = get_project_or_404(db, project_id)
    enforce_audited(db, user, Action.PROJECT_VIEW, project_resource(db, project))
    filters.project_id = project.id
    return list_tasks(db, user, filters)
