import logging
import uuid

from sqlalchemy import case, func, select, update
from sqlalchemy.orm import Session, selectinload

from app.authorization import Action, authorize
from app.authorization.resource_loader import project_resource
from app.authorization.scopes import visible_project_ids
from app.core.exceptions import BadRequestError, ConflictError, NotFoundError
from app.models import Project, ProjectMember, Task, TaskStatus, User
from app.schemas.project import (
    AddMemberRequest,
    MemberRead,
    ProjectCreate,
    ProjectDetail,
    ProjectPermissions,
    ProjectRead,
    ProjectUpdate,
    TaskStatusSummary,
)
from app.schemas.user import UserSummary
from app.services.activity_recorder import EventType, enforce_audited, record

logger = logging.getLogger("app.projects")


def _member_count_subquery():
    return (
        select(func.count(ProjectMember.id))
        .where(ProjectMember.project_id == Project.id)
        .correlate(Project)
        .scalar_subquery()
    )


def _task_count_subquery():
    return (
        select(func.count(Task.id))
        .where(Task.project_id == Project.id)
        .correlate(Project)
        .scalar_subquery()
    )


def _to_read(project: Project, member_count: int, task_count: int) -> ProjectRead:
    return ProjectRead(
        id=project.id,
        name=project.name,
        description=project.description,
        owner=UserSummary.model_validate(project.owner),
        member_count=member_count,
        task_count=task_count,
        created_at=project.created_at,
        updated_at=project.updated_at,
    )


def get_project_or_404(db: Session, project_id: uuid.UUID) -> Project:
    project = db.scalar(
        select(Project).where(Project.id == project_id).options(selectinload(Project.owner))
    )
    if project is None:
        raise NotFoundError("Project not found")
    return project


def get_authorized_project(
    db: Session, user: User, project_id: uuid.UUID, action: Action
) -> Project:
    project = get_project_or_404(db, project_id)
    enforce_audited(db, user, action, project_resource(db, project))
    return project


def list_projects(db: Session, user: User, limit: int | None = None) -> list[ProjectRead]:
    stmt = (
        select(Project, _member_count_subquery(), _task_count_subquery())
        .where(Project.id.in_(visible_project_ids(user.id)))
        .options(selectinload(Project.owner))
        .order_by(Project.created_at.desc())
    )
    if limit:
        stmt = stmt.limit(limit)
    return [_to_read(p, members, tasks) for p, members, tasks in db.execute(stmt).all()]


def create_project(db: Session, user: User, data: ProjectCreate) -> ProjectRead:
    project = Project(name=data.name, description=data.description, owner_id=user.id)
    project.members.append(ProjectMember(user_id=user.id))
    db.add(project)
    db.flush()
    record(
        db,
        EventType.PROJECT_CREATED,
        actor_id=user.id,
        project_id=project.id,
        target_type="project",
        target_id=project.id,
        details={"project_name": project.name},
    )
    db.commit()
    db.refresh(project)
    logger.info("User %s created project %s", user.id, project.id)
    return _to_read(project, member_count=1, task_count=0)


def _task_summary(db: Session, project_id: uuid.UUID) -> TaskStatusSummary:
    row = db.execute(
        select(
            func.count(Task.id),
            func.count(case((Task.status == TaskStatus.TODO, 1))),
            func.count(case((Task.status == TaskStatus.IN_PROGRESS, 1))),
            func.count(case((Task.status == TaskStatus.COMPLETED, 1))),
        ).where(Task.project_id == project_id)
    ).one()
    return TaskStatusSummary(total=row[0], todo=row[1], in_progress=row[2], completed=row[3])


def list_members(db: Session, user: User, project_id: uuid.UUID) -> list[MemberRead]:
    project = get_authorized_project(db, user, project_id, Action.PROJECT_VIEW)
    return _members(db, project)


def _members(db: Session, project: Project) -> list[MemberRead]:
    rows = db.execute(
        select(ProjectMember, User)
        .join(User, User.id == ProjectMember.user_id)
        .where(ProjectMember.project_id == project.id)
        .order_by(ProjectMember.joined_at)
    ).all()
    return [
        MemberRead(
            user_id=member_user.id,
            name=member_user.name,
            email=member_user.email,
            joined_at=membership.joined_at,
            is_owner=member_user.id == project.owner_id,
        )
        for membership, member_user in rows
    ]


def get_project_detail(db: Session, user: User, project_id: uuid.UUID) -> ProjectDetail:
    project = get_project_or_404(db, project_id)
    resource = project_resource(db, project)
    enforce_audited(db, user, Action.PROJECT_VIEW, resource)

    members = _members(db, project)
    summary = _task_summary(db, project.id)
    base = _to_read(project, member_count=len(members), task_count=summary.total)
    permissions = ProjectPermissions(
        can_update=authorize(user, Action.PROJECT_UPDATE, resource).allowed,
        can_delete=authorize(user, Action.PROJECT_DELETE, resource).allowed,
        can_manage_members=authorize(user, Action.PROJECT_MANAGE_MEMBERS, resource).allowed,
        can_create_task=authorize(user, Action.TASK_CREATE, resource).allowed,
        can_view_audit=authorize(user, Action.PROJECT_VIEW_AUDIT, resource).allowed,
    )
    return ProjectDetail(
        **base.model_dump(), members=members, task_summary=summary, permissions=permissions
    )


def update_project(
    db: Session, user: User, project_id: uuid.UUID, data: ProjectUpdate
) -> ProjectDetail:
    project = get_authorized_project(db, user, project_id, Action.PROJECT_UPDATE)
    changed = [
        field
        for field, new in (("name", data.name), ("description", data.description))
        if getattr(project, field) != new
    ]
    previous_name = project.name
    project.name = data.name
    project.description = data.description
    if changed:
        details: dict = {"project_name": data.name, "fields": changed}
        if "name" in changed:
            details["previous_name"] = previous_name
        record(
            db,
            EventType.PROJECT_UPDATED,
            actor_id=user.id,
            project_id=project.id,
            target_type="project",
            target_id=project.id,
            details=details,
        )
    db.commit()
    logger.info("User %s updated project %s", user.id, project.id)
    return get_project_detail(db, user, project_id)


def delete_project(db: Session, user: User, project_id: uuid.UUID) -> None:
    project = get_authorized_project(db, user, project_id, Action.PROJECT_DELETE)
    task_count = db.scalar(select(func.count(Task.id)).where(Task.project_id == project.id))
    # Recorded without a project FK: the project row is deleted in this same transaction.
    record(
        db,
        EventType.PROJECT_DELETED,
        actor_id=user.id,
        target_type="project",
        target_id=project.id,
        details={"project_name": project.name, "deleted_tasks": task_count or 0},
    )
    db.delete(project)
    db.commit()
    logger.info("User %s deleted project %s (members and tasks cascaded)", user.id, project_id)


def add_member(
    db: Session, user: User, project_id: uuid.UUID, data: AddMemberRequest
) -> MemberRead:
    project = get_authorized_project(db, user, project_id, Action.PROJECT_MANAGE_MEMBERS)

    if data.user_id is not None:
        target = db.get(User, data.user_id)
    else:
        target = db.scalar(select(User).where(User.email == data.email))
    if target is None:
        raise NotFoundError("No registered user matches the given email or ID")

    already_member = db.scalar(
        select(ProjectMember.id).where(
            ProjectMember.project_id == project.id, ProjectMember.user_id == target.id
        )
    )
    if already_member:
        raise ConflictError("This user is already a member of the project")

    membership = ProjectMember(project_id=project.id, user_id=target.id)
    db.add(membership)
    record(
        db,
        EventType.MEMBER_ADDED,
        actor_id=user.id,
        project_id=project.id,
        target_type="user",
        target_id=target.id,
        details={"member_name": target.name},
    )
    db.commit()
    db.refresh(membership)
    logger.info("User %s added member %s to project %s", user.id, target.id, project.id)
    return MemberRead(
        user_id=target.id,
        name=target.name,
        email=target.email,
        joined_at=membership.joined_at,
        is_owner=False,
    )


def remove_member(db: Session, user: User, project_id: uuid.UUID, member_id: uuid.UUID) -> None:
    project = get_authorized_project(db, user, project_id, Action.PROJECT_MANAGE_MEMBERS)

    if member_id == project.owner_id:
        raise BadRequestError("The project owner cannot be removed from the project")

    membership = db.scalar(
        select(ProjectMember).where(
            ProjectMember.project_id == project.id, ProjectMember.user_id == member_id
        )
    )
    if membership is None:
        raise NotFoundError("This user is not a member of the project")

    open_tasks = db.execute(
        select(Task.id, Task.title).where(
            Task.project_id == project.id,
            Task.assignee_id == member_id,
            Task.status != TaskStatus.COMPLETED,
        )
    ).all()
    member = db.get(User, member_id)
    member_name = member.name if member else "a former member"
    if open_tasks:
        db.execute(
            update(Task).where(Task.id.in_([t.id for t in open_tasks])).values(assignee_id=None)
        )
    for task_id, task_title in open_tasks:
        record(
            db,
            EventType.TASK_UNASSIGNED,
            actor_id=user.id,
            project_id=project.id,
            target_type="task",
            target_id=task_id,
            details={
                "task_title": task_title,
                "previous_assignee_name": member_name,
                "reason": "member_removed",
            },
        )
    unassigned = len(open_tasks)
    db.delete(membership)
    record(
        db,
        EventType.MEMBER_REMOVED,
        actor_id=user.id,
        project_id=project.id,
        target_type="user",
        target_id=member_id,
        details={"member_name": member_name, "unassigned_tasks": unassigned},
    )
    db.commit()
    logger.info(
        "User %s removed member %s from project %s (%s open tasks unassigned)",
        user.id,
        member_id,
        project.id,
        unassigned,
    )
