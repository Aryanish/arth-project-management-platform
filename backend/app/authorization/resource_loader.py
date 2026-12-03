"""Builds policy resource snapshots from ORM objects.

This is the single place where membership is looked up for authorization purposes.
"""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.authorization.resources import ProjectResource, TaskResource
from app.models import Project, ProjectMember, Task


def project_member_ids(db: Session, project_id: uuid.UUID) -> frozenset[uuid.UUID]:
    rows = db.scalars(select(ProjectMember.user_id).where(ProjectMember.project_id == project_id))
    return frozenset(rows)


def project_member_ids_by_project(
    db: Session, project_ids: set[uuid.UUID]
) -> dict[uuid.UUID, frozenset[uuid.UUID]]:
    """Membership for many projects in a single query (used when listing tasks)."""
    members: dict[uuid.UUID, set[uuid.UUID]] = {project_id: set() for project_id in project_ids}
    if project_ids:
        rows = db.execute(
            select(ProjectMember.project_id, ProjectMember.user_id).where(
                ProjectMember.project_id.in_(project_ids)
            )
        )
        for project_id, user_id in rows:
            members[project_id].add(user_id)
    return {project_id: frozenset(ids) for project_id, ids in members.items()}


def project_resource(db: Session, project: Project) -> ProjectResource:
    return ProjectResource(
        id=project.id,
        owner_id=project.owner_id,
        member_ids=project_member_ids(db, project.id),
    )


def task_resource(db: Session, task: Task, project: ProjectResource | None = None) -> TaskResource:
    if project is None:
        project = project_resource(db, task.project)
    return TaskResource(
        id=task.id,
        project=project,
        created_by=task.created_by,
        assignee_id=task.assignee_id,
        status=task.status,
        priority=task.priority,
        title=task.title,
        description=task.description,
        due_date=task.due_date,
    )
