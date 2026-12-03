import uuid

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.dependencies.auth import get_current_user
from app.dependencies.filters import task_filters
from app.models import User
from app.schemas.common import ApiResponse, PaginatedData, ok
from app.schemas.task import TaskCreate, TaskDetail, TaskListItem, TaskPatch, TaskReplace
from app.services import task_service
from app.services.task_service import TaskFilters

router = APIRouter(tags=["Tasks"])

ERROR_RESPONSES = {
    401: {"description": "Missing, invalid or expired token"},
    403: {"description": "Denied by PBAC policy"},
    404: {"description": "Task or project not found"},
    422: {"description": "Validation failed or completion policy not satisfied"},
}


@router.post(
    "/projects/{project_id}/tasks",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[TaskDetail],
    responses=ERROR_RESPONSES,
    summary="Create a task in a project (policy: task:create, members only)",
)
def create_task(
    project_id: uuid.UUID,
    data: TaskCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return ok(task_service.create_task(db, current_user, project_id, data), "Task created")


@router.get(
    "/projects/{project_id}/tasks",
    response_model=ApiResponse[PaginatedData[TaskListItem]],
    responses=ERROR_RESPONSES,
    summary="List a project's tasks with search, filters and pagination (policy: project:view)",
)
def list_project_tasks(
    project_id: uuid.UUID,
    filters: TaskFilters = Depends(task_filters),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return ok(task_service.list_project_tasks(db, current_user, project_id, filters))


@router.get(
    "/tasks",
    response_model=ApiResponse[PaginatedData[TaskListItem]],
    summary="Search, filter and paginate tasks across all projects visible to the user",
)
def list_tasks(
    filters: TaskFilters = Depends(task_filters),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return ok(task_service.list_tasks(db, current_user, filters))


@router.get(
    "/tasks/{task_id}",
    response_model=ApiResponse[TaskDetail],
    responses=ERROR_RESPONSES,
    summary="Get a task with the caller's permissions (policy: task:view)",
)
def get_task(
    task_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return ok(task_service.get_task(db, current_user, task_id))


@router.put(
    "/tasks/{task_id}",
    response_model=ApiResponse[TaskDetail],
    responses=ERROR_RESPONSES,
    summary="Replace a task (policy: task:update; task:complete when status is Completed)",
)
def replace_task(
    task_id: uuid.UUID,
    data: TaskReplace,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    task = task_service.update_task(db, current_user, task_id, data.model_dump())
    return ok(task, "Task updated")


@router.patch(
    "/tasks/{task_id}",
    response_model=ApiResponse[TaskDetail],
    responses=ERROR_RESPONSES,
    summary="Partially update a task (policy: task:update; task:complete when completing)",
)
def patch_task(
    task_id: uuid.UUID,
    data: TaskPatch,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    task = task_service.update_task(db, current_user, task_id, data.model_dump(exclude_unset=True))
    return ok(task, "Task updated")


@router.delete(
    "/tasks/{task_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=ERROR_RESPONSES,
    summary="Delete a task (policy: task:delete, owner only and only while Todo)",
)
def delete_task(
    task_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    task_service.delete_task(db, current_user, task_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
