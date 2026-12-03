"""Pure unit tests for the centralized PBAC engine (no database involved).

Covers every scenario in the assignment's authorization test table, verifying both
allowed and denied decisions.
"""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import pytest

from app.authorization import Action, authorize, enforce
from app.authorization.authorization_errors import AuthorizationError, PolicyValidationError
from app.authorization.policy_engine import PolicyEngine
from app.authorization.resources import ProjectResource, TaskResource
from app.models.enums import TaskPriority, TaskStatus


@dataclass(frozen=True)
class FakeUser:
    id: uuid.UUID


OWNER = FakeUser(uuid.uuid4())
MEMBER = FakeUser(uuid.uuid4())
ASSIGNEE = FakeUser(uuid.uuid4())
OUTSIDER = FakeUser(uuid.uuid4())

PROJECT = ProjectResource(
    id=uuid.uuid4(),
    owner_id=OWNER.id,
    member_ids=frozenset({OWNER.id, MEMBER.id, ASSIGNEE.id}),
)


def make_task(**overrides) -> TaskResource:
    values = dict(
        id=uuid.uuid4(),
        project=PROJECT,
        created_by=MEMBER.id,
        assignee_id=ASSIGNEE.id,
        status=TaskStatus.TODO,
        priority=TaskPriority.HIGH,
        title="Write docs",
        description="Document the PBAC engine",
        due_date=datetime.now(UTC) + timedelta(days=3),
    )
    values.update(overrides)
    return TaskResource(**values)


def allowed(user, action, resource) -> bool:
    return authorize(user, action, resource).allowed


# Policy 1: Project visibility
def test_project_member_can_view_project():
    assert allowed(MEMBER, Action.PROJECT_VIEW, PROJECT)


def test_project_owner_can_view_project():
    assert allowed(OWNER, Action.PROJECT_VIEW, PROJECT)


def test_non_member_cannot_view_project():
    assert not allowed(OUTSIDER, Action.PROJECT_VIEW, PROJECT)


# Policy 2: Project update
def test_owner_can_update_project():
    assert allowed(OWNER, Action.PROJECT_UPDATE, PROJECT)


def test_member_cannot_update_project():
    assert not allowed(MEMBER, Action.PROJECT_UPDATE, PROJECT)


def test_outsider_cannot_update_project():
    assert not allowed(OUTSIDER, Action.PROJECT_UPDATE, PROJECT)


# Policy 3: Project delete
def test_owner_can_delete_project():
    assert allowed(OWNER, Action.PROJECT_DELETE, PROJECT)


def test_non_owner_cannot_delete_project():
    assert not allowed(MEMBER, Action.PROJECT_DELETE, PROJECT)
    assert not allowed(OUTSIDER, Action.PROJECT_DELETE, PROJECT)


# Membership management
def test_only_owner_can_manage_members():
    assert allowed(OWNER, Action.PROJECT_MANAGE_MEMBERS, PROJECT)
    assert not allowed(MEMBER, Action.PROJECT_MANAGE_MEMBERS, PROJECT)


# Audit log (owner only: it also records denied attempts by non-members)
def test_only_the_owner_can_view_the_audit_log():
    assert allowed(OWNER, Action.PROJECT_VIEW_AUDIT, PROJECT)
    assert not allowed(MEMBER, Action.PROJECT_VIEW_AUDIT, PROJECT)
    assert not allowed(OUTSIDER, Action.PROJECT_VIEW_AUDIT, PROJECT)


def test_audit_log_denial_names_the_failed_condition():
    decision = authorize(MEMBER, Action.PROJECT_VIEW_AUDIT, PROJECT)
    assert [f["condition"] for f in decision.failures] == ["is_project_owner"]
    assert decision.reason == "Only the project owner can view this project's audit log"


# Policy 4: Task creation
def test_member_can_create_task():
    assert allowed(MEMBER, Action.TASK_CREATE, PROJECT)


def test_non_member_cannot_create_task():
    assert not allowed(OUTSIDER, Action.TASK_CREATE, PROJECT)


# Task visibility
def test_member_can_view_task_and_outsider_cannot():
    task = make_task()
    assert allowed(OWNER, Action.TASK_VIEW, task)
    assert not allowed(OUTSIDER, Action.TASK_VIEW, task)


# Policy 5: Task update
def test_task_creator_can_update_task():
    assert allowed(MEMBER, Action.TASK_UPDATE, make_task(created_by=MEMBER.id))


def test_task_assignee_can_update_task():
    assert allowed(ASSIGNEE, Action.TASK_UPDATE, make_task(assignee_id=ASSIGNEE.id))


def test_unrelated_member_cannot_update_task():
    task = make_task(created_by=MEMBER.id, assignee_id=ASSIGNEE.id)
    assert not allowed(OWNER, Action.TASK_UPDATE, task)


def test_outsider_cannot_update_task():
    assert not allowed(OUTSIDER, Action.TASK_UPDATE, make_task())


def test_creator_removed_from_project_cannot_update_task():
    former_member_project = ProjectResource(PROJECT.id, OWNER.id, frozenset({OWNER.id}))
    task = make_task(project=former_member_project, created_by=MEMBER.id, assignee_id=None)
    assert not allowed(MEMBER, Action.TASK_UPDATE, task)


# Policy 6: Task delete
def test_owner_can_delete_todo_task():
    assert allowed(OWNER, Action.TASK_DELETE, make_task(status=TaskStatus.TODO))


def test_owner_cannot_delete_in_progress_task():
    assert not allowed(OWNER, Action.TASK_DELETE, make_task(status=TaskStatus.IN_PROGRESS))


def test_owner_cannot_delete_completed_task():
    assert not allowed(OWNER, Action.TASK_DELETE, make_task(status=TaskStatus.COMPLETED))


def test_non_owner_cannot_delete_todo_task():
    task = make_task(status=TaskStatus.TODO)
    assert not allowed(MEMBER, Action.TASK_DELETE, task)
    assert not allowed(ASSIGNEE, Action.TASK_DELETE, task)


# Policy 7: Task completion
def test_fully_specified_assigned_task_can_be_completed():
    assert allowed(ASSIGNEE, Action.TASK_COMPLETE, make_task())


def test_task_without_assignee_cannot_be_completed():
    decision = authorize(MEMBER, Action.TASK_COMPLETE, make_task(assignee_id=None))
    assert not decision.allowed
    assert [f["condition"] for f in decision.failures] == ["task_has_assignee"]


@pytest.mark.parametrize(
    "overrides,missing",
    [
        ({"description": None}, ["description"]),
        ({"description": "   "}, ["description"]),
        ({"due_date": None}, ["due_date"]),
        ({"title": ""}, ["title"]),
        ({"description": "", "due_date": None}, ["description", "due_date"]),
    ],
)
def test_task_with_incomplete_fields_cannot_be_completed(overrides, missing):
    decision = authorize(ASSIGNEE, Action.TASK_COMPLETE, make_task(**overrides))
    assert not decision.allowed
    assert decision.failures[0]["missing_fields"] == missing


# enforce(): deny decisions become the right application errors
def test_enforce_raises_403_error_for_forbidden_actions():
    with pytest.raises(AuthorizationError) as exc_info:
        enforce(OUTSIDER, Action.PROJECT_VIEW, PROJECT)
    assert exc_info.value.status_code == 403


def test_enforce_raises_422_error_for_completion_requirements():
    with pytest.raises(PolicyValidationError) as exc_info:
        enforce(ASSIGNEE, Action.TASK_COMPLETE, make_task(assignee_id=None, due_date=None))
    assert exc_info.value.status_code == 422
    conditions = [f["condition"] for f in exc_info.value.errors]
    assert conditions == ["task_has_assignee", "task_required_fields_complete"]


def test_enforce_returns_decision_when_allowed():
    assert enforce(OWNER, Action.PROJECT_DELETE, PROJECT).allowed


# Engine safety properties
def test_unknown_action_is_denied_by_default():
    empty_engine = PolicyEngine()
    assert not empty_engine.authorize(OWNER, Action.PROJECT_VIEW, PROJECT).allowed


def test_policy_rejects_wrong_resource_type():
    with pytest.raises(TypeError):
        authorize(OWNER, Action.TASK_DELETE, PROJECT)


def test_every_action_has_a_policy():
    from app.authorization import policy_engine

    assert set(policy_engine.policies) == set(Action)
