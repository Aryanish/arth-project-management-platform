from sqlalchemy import case, distinct, func, select
from sqlalchemy.orm import Session, selectinload

from app.authorization.scopes import visible_project_ids
from app.models import Task, TaskStatus, User
from app.schemas.dashboard import DashboardStats
from app.schemas.task import TaskRead
from app.services.project_service import list_projects

RECENT_LIMIT = 5


def get_stats(db: Session, user: User) -> DashboardStats:
    visible = visible_project_ids(user.id)
    total_projects = db.scalar(select(func.count()).select_from(visible.subquery())) or 0

    not_completed = Task.status != TaskStatus.COMPLETED
    row = db.execute(
        select(
            func.count(Task.id),
            func.count(case((Task.status == TaskStatus.COMPLETED, 1))),
            func.count(case((Task.status == TaskStatus.TODO, 1))),
            func.count(case((Task.status == TaskStatus.IN_PROGRESS, 1))),
            func.count(distinct(case((not_completed, Task.project_id)))),
            func.count(case(((Task.assignee_id == user.id) & not_completed, 1))),
        ).where(Task.project_id.in_(visible))
    ).one()
    total_tasks, completed, todo, in_progress, active_projects, my_open = row

    recent_tasks = db.scalars(
        select(Task)
        .where(Task.project_id.in_(visible))
        .options(
            selectinload(Task.project), selectinload(Task.creator), selectinload(Task.assignee)
        )
        .order_by(Task.updated_at.desc())
        .limit(RECENT_LIMIT)
    ).all()

    return DashboardStats(
        total_projects=total_projects,
        active_projects=active_projects,
        total_tasks=total_tasks,
        completed_tasks=completed,
        pending_tasks=total_tasks - completed,
        todo_tasks=todo,
        in_progress_tasks=in_progress,
        my_open_tasks=my_open,
        recent_projects=list_projects(db, user, limit=RECENT_LIMIT),
        recent_tasks=[TaskRead.model_validate(t) for t in recent_tasks],
    )
