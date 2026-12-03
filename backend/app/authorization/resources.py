"""Immutable snapshots of the attributes that policies are allowed to look at.

Policies never touch the database or ORM objects directly. Services build these
snapshots (see `resource_loader.py`) and hand them to the policy engine, which keeps
every policy a pure function of (subject, resource).
"""

import uuid
from dataclasses import dataclass, field, replace
from datetime import datetime
from typing import Any, Protocol

from app.models.enums import TaskPriority, TaskStatus


class Subject(Protocol):
    id: uuid.UUID


@dataclass(frozen=True)
class ProjectResource:
    id: uuid.UUID
    owner_id: uuid.UUID
    member_ids: frozenset[uuid.UUID] = field(default_factory=frozenset)

    resource_type = "project"


@dataclass(frozen=True)
class TaskResource:
    id: uuid.UUID | None
    project: ProjectResource
    created_by: uuid.UUID
    assignee_id: uuid.UUID | None
    status: TaskStatus
    priority: TaskPriority | None
    title: str | None
    description: str | None
    due_date: datetime | None

    resource_type = "task"

    def with_changes(self, **changes: Any) -> "TaskResource":
        """Return the task as it would look after applying `changes`."""
        return replace(self, **changes)


Resource = ProjectResource | TaskResource
