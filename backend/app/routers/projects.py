import uuid

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.dependencies.auth import get_current_user
from app.models import User
from app.schemas.common import ApiResponse, ok
from app.schemas.project import (
    AddMemberRequest,
    MemberRead,
    ProjectCreate,
    ProjectDetail,
    ProjectRead,
    ProjectUpdate,
)
from app.services import project_service

router = APIRouter(prefix="/projects", tags=["Projects"])
members_router = APIRouter(prefix="/projects/{project_id}/members", tags=["Project Members"])

ERROR_RESPONSES = {
    401: {"description": "Missing, invalid or expired token"},
    403: {"description": "Denied by PBAC policy"},
    404: {"description": "Project not found"},
}


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[ProjectRead],
    summary="Create a project (the creator becomes owner and member)",
)
def create_project(
    data: ProjectCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return ok(project_service.create_project(db, current_user, data), "Project created")


@router.get(
    "",
    response_model=ApiResponse[list[ProjectRead]],
    summary="List projects the current user is a member of",
)
def list_projects(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return ok(project_service.list_projects(db, current_user))


@router.get(
    "/{project_id}",
    response_model=ApiResponse[ProjectDetail],
    responses=ERROR_RESPONSES,
    summary="Get a project with members and task summary (policy: project:view)",
)
def get_project(
    project_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return ok(project_service.get_project_detail(db, current_user, project_id))


@router.put(
    "/{project_id}",
    response_model=ApiResponse[ProjectDetail],
    responses=ERROR_RESPONSES,
    summary="Update a project (policy: project:update, owner only)",
)
def update_project(
    project_id: uuid.UUID,
    data: ProjectUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return ok(project_service.update_project(db, current_user, project_id, data), "Project updated")


@router.delete(
    "/{project_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=ERROR_RESPONSES,
    summary="Delete a project and its members/tasks (policy: project:delete, owner only)",
)
def delete_project(
    project_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project_service.delete_project(db, current_user, project_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@members_router.get(
    "",
    response_model=ApiResponse[list[MemberRead]],
    responses=ERROR_RESPONSES,
    summary="List project members (policy: project:view)",
)
def list_members(
    project_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return ok(project_service.list_members(db, current_user, project_id))


@members_router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[MemberRead],
    responses={**ERROR_RESPONSES, 409: {"description": "User is already a member"}},
    summary="Add a registered user to the project (policy: project:manage_members)",
)
def add_member(
    project_id: uuid.UUID,
    data: AddMemberRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return ok(project_service.add_member(db, current_user, project_id, data), "Member added")


@members_router.delete(
    "/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={**ERROR_RESPONSES, 400: {"description": "The owner cannot be removed"}},
    summary="Remove a member; their open tasks are unassigned (policy: project:manage_members)",
)
def remove_member(
    project_id: uuid.UUID,
    user_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project_service.remove_member(db, current_user, project_id, user_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
