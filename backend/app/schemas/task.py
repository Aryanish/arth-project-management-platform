import enum
import uuid
from datetime import UTC, datetime

from pydantic import BaseModel, Field, field_validator

from app.models.enums import TaskPriority, TaskStatus
from app.schemas.common import ORMModel
from app.schemas.user import UserSummary


def _clean_title(value: str) -> str:
    value = value.strip()
    if len(value) < 2:
        raise ValueError("Title must contain at least 2 characters")
    return value


def _clean_description(value: str | None) -> str | None:
    if value is None:
        return None
    value = value.strip()
    return value or None


def _as_utc(value: datetime | None) -> datetime | None:
    if value is not None and value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value


class _TaskFields(BaseModel):
    @field_validator("title", check_fields=False)
    @classmethod
    def clean_title(cls, value: str | None) -> str | None:
        return None if value is None else _clean_title(value)

    @field_validator("description", check_fields=False)
    @classmethod
    def clean_description(cls, value: str | None) -> str | None:
        return _clean_description(value)

    @field_validator("due_date", check_fields=False)
    @classmethod
    def normalize_due_date(cls, value: datetime | None) -> datetime | None:
        return _as_utc(value)


class TaskCreate(_TaskFields):
    title: str = Field(min_length=2, max_length=200, examples=["Design login page"])
    description: str | None = Field(default=None, max_length=5000)
    assignee_id: uuid.UUID | None = None
    priority: TaskPriority = TaskPriority.MEDIUM
    due_date: datetime | None = Field(default=None, examples=["2026-12-31T00:00:00Z"])


class TaskReplace(_TaskFields):
    """PUT body: full replacement of every editable field."""

    title: str = Field(min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=5000)
    assignee_id: uuid.UUID | None = None
    priority: TaskPriority
    status: TaskStatus
    due_date: datetime | None = None


class TaskPatch(_TaskFields):
    """PATCH body: only the provided fields are changed."""

    title: str | None = Field(default=None, min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=5000)
    assignee_id: uuid.UUID | None = None
    priority: TaskPriority | None = None
    status: TaskStatus | None = None
    due_date: datetime | None = None


class ProjectRef(ORMModel):
    id: uuid.UUID
    name: str


class TaskPermissions(BaseModel):
    can_update: bool
    can_delete: bool
    can_complete: bool


class TaskRead(ORMModel):
    id: uuid.UUID
    project: ProjectRef
    title: str
    description: str | None
    status: TaskStatus
    priority: TaskPriority
    due_date: datetime | None
    creator: UserSummary
    assignee: UserSummary | None
    created_at: datetime
    updated_at: datetime


class TaskListItem(TaskRead):
    """A task in a list, with what the caller may do with it (drives drag and drop in the UI)."""

    permissions: TaskPermissions


class TaskDetail(TaskListItem):
    pass


class TaskSortField(str, enum.Enum):
    CREATED_AT = "created_at"
    UPDATED_AT = "updated_at"
    DUE_DATE = "due_date"
    TITLE = "title"


class SortOrder(str, enum.Enum):
    ASC = "asc"
    DESC = "desc"
