import uuid
from datetime import datetime

from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator

from app.schemas.common import ORMModel
from app.schemas.user import UserSummary


def _clean_name(value: str) -> str:
    value = value.strip()
    if len(value) < 2:
        raise ValueError("Project name must contain at least 2 characters")
    return value


def _clean_description(value: str | None) -> str | None:
    if value is None:
        return None
    value = value.strip()
    return value or None


class ProjectCreate(BaseModel):
    name: str = Field(min_length=2, max_length=150, examples=["Website Redesign"])
    description: str | None = Field(default=None, max_length=2000, examples=["Q1 marketing site"])

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        return _clean_name(value)

    @field_validator("description")
    @classmethod
    def clean_description(cls, value: str | None) -> str | None:
        return _clean_description(value)


class ProjectUpdate(ProjectCreate):
    pass


class ProjectRead(ORMModel):
    id: uuid.UUID
    name: str
    description: str | None
    owner: UserSummary
    member_count: int = 0
    task_count: int = 0
    created_at: datetime
    updated_at: datetime


class MemberRead(BaseModel):
    user_id: uuid.UUID
    name: str
    email: EmailStr
    joined_at: datetime
    is_owner: bool


class TaskStatusSummary(BaseModel):
    total: int = 0
    todo: int = 0
    in_progress: int = 0
    completed: int = 0


class ProjectPermissions(BaseModel):
    can_update: bool
    can_delete: bool
    can_manage_members: bool
    can_create_task: bool
    can_view_audit: bool


class ProjectDetail(ProjectRead):
    members: list[MemberRead]
    task_summary: TaskStatusSummary
    permissions: ProjectPermissions


class AddMemberRequest(BaseModel):
    email: EmailStr | None = Field(default=None, examples=["teammate@example.com"])
    user_id: uuid.UUID | None = None

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str | None) -> str | None:
        return value.lower() if value else value

    @model_validator(mode="after")
    def exactly_one_identifier(self) -> "AddMemberRequest":
        if (self.email is None) == (self.user_id is None):
            raise ValueError("Provide either 'email' or 'user_id', but not both")
        return self
