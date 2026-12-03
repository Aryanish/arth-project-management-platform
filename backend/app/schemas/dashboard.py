from pydantic import BaseModel, Field

from app.schemas.project import ProjectRead
from app.schemas.task import TaskRead


class DashboardStats(BaseModel):
    total_projects: int = Field(description="Projects the user is a member of")
    active_projects: int = Field(
        description="Visible projects with at least one task not Completed"
    )
    total_tasks: int = Field(description="Tasks across all visible projects")
    completed_tasks: int
    pending_tasks: int = Field(description="Tasks whose status is not Completed")
    todo_tasks: int
    in_progress_tasks: int
    my_open_tasks: int = Field(description="Tasks assigned to the user that are not Completed")
    recent_projects: list[ProjectRead]
    recent_tasks: list[TaskRead]
