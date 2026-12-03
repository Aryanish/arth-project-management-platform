"""List endpoints power the board and calendar: per-task permissions and due-date filters."""

import pytest
from sqlalchemy import event

from app.tests.api.conftest import FULL_TASK


def project_tasks(client, user, project_id: str, **params):
    response = client.get(
        f"/api/projects/{project_id}/tasks", params={"limit": 100, **params}, headers=user.headers
    )
    assert response.status_code == 200, response.text
    return response.json()["data"]["items"]


def by_title(items: list[dict]) -> dict[str, dict]:
    return {item["title"]: item for item in items}


# Permission flags
def test_list_items_carry_flags_for_each_role(api, client, team):
    pid = team.project["id"]
    api.create_task(team.owner, pid, title="Owner task")
    api.create_task(team.member, pid, title="Member task", assignee_id=team.assignee.id)

    expected = {
        # viewer -> {task title: (can_update, can_delete)}
        "owner": {"Owner task": (True, True), "Member task": (False, True)},
        "member": {"Owner task": (False, False), "Member task": (True, False)},
        "assignee": {"Owner task": (False, False), "Member task": (True, False)},
    }
    for role, per_task in expected.items():
        items = by_title(project_tasks(client, getattr(team, role), pid))
        for title, (can_update, can_delete) in per_task.items():
            permissions = items[title]["permissions"]
            assert permissions["can_update"] is can_update, (role, title)
            assert permissions["can_delete"] is can_delete, (role, title)


def test_can_complete_reflects_assignee_and_required_fields(api, client, team):
    pid = team.project["id"]
    api.create_task(team.owner, pid, title="Bare")
    api.create_task(
        team.owner,
        pid,
        title="Ready",
        assignee_id=team.assignee.id,
        **{k: v for k, v in FULL_TASK.items() if k != "title"},
    )
    items = by_title(project_tasks(client, team.owner, pid))
    assert items["Bare"]["permissions"]["can_complete"] is False
    assert items["Ready"]["permissions"]["can_complete"] is True


def test_list_flags_match_the_detail_endpoint(api, client, team):
    pid = team.project["id"]
    api.create_task(team.owner, pid, title="One")
    api.create_task(team.member, pid, title="Two", assignee_id=team.assignee.id)
    for user in (team.owner, team.member, team.assignee):
        for item in project_tasks(client, user, pid):
            detail = client.get(f"/api/tasks/{item['id']}", headers=user.headers).json()["data"]
            assert item["permissions"] == detail["permissions"]


def test_global_task_list_has_flags_across_projects(api, client, team):
    other = api.create_project(team.member, "Member's own project")
    api.create_task(team.owner, team.project["id"], title="In team project")
    api.create_task(team.member, other["id"], title="In own project")

    response = client.get("/api/tasks", headers=team.member.headers)
    items = by_title(response.json()["data"]["items"])
    assert items["In team project"]["permissions"]["can_update"] is False
    assert items["In own project"]["permissions"]["can_update"] is True
    assert items["In own project"]["permissions"]["can_delete"] is True  # owner of that project


def test_flags_do_not_add_queries_per_task(api, client, team, engine):
    pid = team.project["id"]
    api.create_task(team.owner, pid, title="First")

    def count_queries() -> int:
        statements: list[str] = []

        def record(conn, cursor, statement, *args):
            statements.append(statement)

        event.listen(engine, "before_cursor_execute", record)
        try:
            project_tasks(client, team.owner, pid)
        finally:
            event.remove(engine, "before_cursor_execute", record)
        return len(statements)

    few = count_queries()
    for index in range(8):
        api.create_task(team.owner, pid, title=f"More {index}")
    assert count_queries() == few


# Due-date filters
@pytest.fixture
def scheduled(api, team):
    pid = team.project["id"]
    api.create_task(team.owner, pid, title="Start", due_date="2030-03-01T00:00:00Z")
    api.create_task(team.owner, pid, title="End", due_date="2030-03-31T23:30:00Z")
    api.create_task(team.owner, pid, title="Next month", due_date="2030-04-01T00:00:00Z")
    api.create_task(team.owner, pid, title="Unscheduled")
    return pid


def titles(items: list[dict]) -> set[str]:
    return {item["title"] for item in items}


def test_due_range_is_inclusive_of_both_days(client, team, scheduled):
    items = project_tasks(client, team.owner, scheduled, due_from="2030-03-01", due_to="2030-03-31")
    assert titles(items) == {"Start", "End"}


def test_due_from_and_due_to_work_independently(client, team, scheduled):
    after = project_tasks(client, team.owner, scheduled, due_from="2030-04-01")
    assert titles(after) == {"Next month"}
    before = project_tasks(client, team.owner, scheduled, due_to="2030-03-01")
    assert titles(before) == {"Start"}


def test_has_due_date_filter(client, team, scheduled):
    assert titles(project_tasks(client, team.owner, scheduled, has_due_date="false")) == {
        "Unscheduled"
    }
    assert titles(project_tasks(client, team.owner, scheduled, has_due_date="true")) == {
        "Start",
        "End",
        "Next month",
    }


def test_due_range_works_on_the_global_list(client, team, scheduled):
    response = client.get(
        "/api/tasks",
        params={"due_from": "2030-03-31", "due_to": "2030-03-31"},
        headers=team.owner.headers,
    )
    assert titles(response.json()["data"]["items"]) == {"End"}


@pytest.mark.parametrize(
    "params",
    [
        {"due_from": "2030-03-31", "due_to": "2030-03-01"},
        {"due_from": "not-a-date"},
        {"has_due_date": "maybe"},
    ],
)
def test_invalid_due_filters_are_rejected(client, team, scheduled, params):
    response = client.get(
        f"/api/projects/{scheduled}/tasks", params=params, headers=team.owner.headers
    )
    assert response.status_code == 422
