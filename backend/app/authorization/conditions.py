"""Reusable, named attribute checks that policies are composed from.

Each condition is a pure predicate over (subject, resource). Conditions are kept in a
registry so they can be referenced by name, which is what allows policies to be
declared as data in `policies.yaml`. `resource_types` lists the snapshots a condition
can be evaluated on; the policy loader rejects any other combination.
"""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from app.authorization.resources import ProjectResource, Resource, Subject, TaskResource
from app.models.enums import TaskStatus

REQUIRED_TASK_FIELDS_FOR_COMPLETION = ("title", "description", "priority", "due_date")

ANY_RESOURCE = frozenset({"project", "task"})
TASK_ONLY = frozenset({"task"})


@dataclass(frozen=True)
class Condition:
    name: str
    failure_message: str
    check: Callable[[Subject, Resource], bool]
    details: Callable[[Subject, Resource], Any] | None = None
    resource_types: frozenset[str] = ANY_RESOURCE


def _project_of(resource: Resource) -> ProjectResource:
    return resource.project if isinstance(resource, TaskResource) else resource


def _require_task(resource: Resource) -> TaskResource:
    if not isinstance(resource, TaskResource):
        raise TypeError(f"Condition requires a task resource, got {type(resource).__name__}")
    return resource


def missing_required_task_fields(task: TaskResource) -> list[str]:
    missing = []
    for field_name in REQUIRED_TASK_FIELDS_FOR_COMPLETION:
        value = getattr(task, field_name)
        if value is None or (isinstance(value, str) and not value.strip()):
            missing.append(field_name)
    return missing


def is_project_member(subject: Subject, resource: Resource) -> bool:
    return subject.id in _project_of(resource).member_ids


def is_project_owner(subject: Subject, resource: Resource) -> bool:
    return subject.id == _project_of(resource).owner_id


def is_task_creator(subject: Subject, resource: Resource) -> bool:
    return subject.id == _require_task(resource).created_by


def is_task_assignee(subject: Subject, resource: Resource) -> bool:
    task = _require_task(resource)
    return task.assignee_id is not None and subject.id == task.assignee_id


def task_status_is_todo(subject: Subject, resource: Resource) -> bool:
    return _require_task(resource).status == TaskStatus.TODO


def task_has_assignee(subject: Subject, resource: Resource) -> bool:
    return _require_task(resource).assignee_id is not None


def task_required_fields_complete(subject: Subject, resource: Resource) -> bool:
    return not missing_required_task_fields(_require_task(resource))


CONDITIONS: dict[str, Condition] = {
    condition.name: condition
    for condition in (
        Condition(
            "is_project_member",
            "You are not a member of this project",
            is_project_member,
        ),
        Condition(
            "is_project_owner",
            "Only the project owner can perform this action",
            is_project_owner,
        ),
        Condition(
            "is_task_creator",
            "You did not create this task",
            is_task_creator,
            resource_types=TASK_ONLY,
        ),
        Condition(
            "is_task_assignee",
            "This task is not assigned to you",
            is_task_assignee,
            resource_types=TASK_ONLY,
        ),
        Condition(
            "task_status_is_todo",
            "Only tasks with status 'Todo' can be deleted",
            task_status_is_todo,
            resource_types=TASK_ONLY,
        ),
        Condition(
            "task_has_assignee",
            "A task must have an assignee before it can be completed",
            task_has_assignee,
            resource_types=TASK_ONLY,
        ),
        Condition(
            "task_required_fields_complete",
            "All required task information must be filled in before completion",
            task_required_fields_complete,
            details=lambda subject, resource: {
                "missing_fields": missing_required_task_fields(_require_task(resource))
            },
            resource_types=TASK_ONLY,
        ),
    )
}


def get_condition(name: str) -> Condition:
    try:
        return CONDITIONS[name]
    except KeyError as exc:
        raise KeyError(f"Unknown policy condition '{name}'") from exc
