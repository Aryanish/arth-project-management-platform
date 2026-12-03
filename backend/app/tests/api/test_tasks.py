import uuid

import pytest

from app.tests.api.conftest import FULL_TASK


def tasks_url(project_id: str) -> str:
    return f"/api/projects/{project_id}/tasks"


# Create / read
def test_member_creates_task_with_defaults(client, team):
    response = client.post(
        tasks_url(team.project["id"]), json={"title": "Write spec"}, headers=team.member.headers
    )
    assert response.status_code == 201
    task = response.json()["data"]
    assert task["status"] == "Todo"
    assert task["priority"] == "Medium"
    assert task["creator"]["id"] == team.member.id
    assert task["assignee"] is None
    assert task["project"] == {"id": team.project["id"], "name": "Team Project"}
    assert task["permissions"]["can_update"] is True


def test_non_member_cannot_create_task(client, team):
    response = client.post(
        tasks_url(team.project["id"]), json={"title": "Sneaky"}, headers=team.outsider.headers
    )
    assert response.status_code == 403


def test_task_creation_in_unknown_project_returns_404(client, team):
    response = client.post(
        tasks_url(str(uuid.uuid4())), json={"title": "x y"}, headers=team.owner.headers
    )
    assert response.status_code == 404


@pytest.mark.parametrize(
    "body,field",
    [
        ({"title": ""}, "title"),
        ({"title": "ok title", "priority": "Urgent"}, "priority"),
        ({"title": "ok title", "due_date": "2020-01-01T00:00:00Z"}, "due_date"),
        ({"description": "missing title"}, "title"),
    ],
)
def test_task_creation_validation(client, team, body, field):
    response = client.post(tasks_url(team.project["id"]), json=body, headers=team.member.headers)
    assert response.status_code == 422
    assert field in [e["field"] for e in response.json()["errors"]]


def test_assignee_must_be_project_member(client, team):
    response = client.post(
        tasks_url(team.project["id"]),
        json={"title": "Assign outsider", "assignee_id": team.outsider.id},
        headers=team.member.headers,
    )
    assert response.status_code == 422
    assert response.json()["errors"][0]["field"] == "assignee_id"


def test_member_can_retrieve_task_and_non_member_cannot(client, api, team):
    task = api.create_task(team.member, team.project["id"])
    assert client.get(f"/api/tasks/{task['id']}", headers=team.owner.headers).status_code == 200
    assert client.get(f"/api/tasks/{task['id']}", headers=team.outsider.headers).status_code == 403
    assert client.get(f"/api/tasks/{uuid.uuid4()}", headers=team.owner.headers).status_code == 404


# Update
def test_creator_can_update_task(api, team):
    task = api.create_task(team.member, team.project["id"])
    response = api.patch_task(team.member, task["id"], title="Renamed", priority="Low")
    assert response.status_code == 200
    assert response.json()["data"]["title"] == "Renamed"
    assert response.json()["data"]["priority"] == "Low"


def test_assignee_can_update_task(api, team):
    task = api.create_task(team.member, team.project["id"], assignee_id=team.assignee.id)
    response = api.patch_task(team.assignee, task["id"], status="In Progress")
    assert response.status_code == 200
    assert response.json()["data"]["status"] == "In Progress"


def test_unrelated_users_cannot_update_task(api, team):
    task = api.create_task(team.member, team.project["id"], assignee_id=team.assignee.id)
    assert api.patch_task(team.owner, task["id"], title="Owner edit").status_code == 403
    assert api.patch_task(team.outsider, task["id"], title="Outsider").status_code == 403


def test_reassigning_to_non_member_is_rejected(api, team):
    task = api.create_task(team.member, team.project["id"])
    response = api.patch_task(team.member, task["id"], assignee_id=team.outsider.id)
    assert response.status_code == 422


def test_patch_rejects_null_for_required_fields(api, team):
    task = api.create_task(team.member, team.project["id"])
    assert api.patch_task(team.member, task["id"], title=None).status_code == 422
    assert api.patch_task(team.member, task["id"], status=None).status_code == 422


def test_put_replaces_all_editable_fields(client, api, team):
    task = api.create_task(team.member, team.project["id"], **FULL_TASK)
    response = client.put(
        f"/api/tasks/{task['id']}",
        json={"title": "Replaced", "priority": "Low", "status": "In Progress"},
        headers=team.member.headers,
    )
    assert response.status_code == 200
    data = response.json()["data"]
    assert (data["title"], data["priority"], data["status"]) == ("Replaced", "Low", "In Progress")
    assert data["description"] is None and data["due_date"] is None


def test_put_requires_full_body(client, api, team):
    task = api.create_task(team.member, team.project["id"])
    response = client.put(
        f"/api/tasks/{task['id']}", json={"title": "Only title"}, headers=team.member.headers
    )
    assert response.status_code == 422


# Completion policy via the API
def test_completion_requires_assignee_and_required_fields(api, team):
    task = api.create_task(team.member, team.project["id"], title="Bare task")
    response = api.patch_task(team.member, task["id"], status="Completed")
    assert response.status_code == 422
    conditions = [e["condition"] for e in response.json()["errors"]]
    assert conditions == ["task_has_assignee", "task_required_fields_complete"]
    assert response.json()["errors"][1]["missing_fields"] == ["description", "due_date"]


def test_completion_can_supply_missing_fields_in_same_request(api, team):
    task = api.create_task(team.member, team.project["id"], title="Fill on complete")
    response = api.patch_task(
        team.member,
        task["id"],
        status="Completed",
        assignee_id=team.assignee.id,
        description="Done now",
        due_date="2030-06-01T00:00:00Z",
    )
    assert response.status_code == 200
    assert response.json()["data"]["status"] == "Completed"


def test_completed_task_cannot_lose_required_information(api, team):
    task = api.create_task(
        team.member, team.project["id"], assignee_id=team.assignee.id, **FULL_TASK
    )
    assert api.patch_task(team.assignee, task["id"], status="Completed").status_code == 200
    response = api.patch_task(team.assignee, task["id"], description="")
    assert response.status_code == 422


# Delete
def test_owner_can_delete_todo_task(client, api, team):
    task = api.create_task(team.member, team.project["id"])
    assert client.delete(f"/api/tasks/{task['id']}", headers=team.owner.headers).status_code == 204
    assert client.get(f"/api/tasks/{task['id']}", headers=team.owner.headers).status_code == 404


def test_in_progress_task_cannot_be_deleted(client, api, team):
    task = api.create_task(team.member, team.project["id"])
    api.patch_task(team.member, task["id"], status="In Progress")
    assert client.delete(f"/api/tasks/{task['id']}", headers=team.owner.headers).status_code == 403


def test_non_owner_cannot_delete_task(client, api, team):
    task = api.create_task(team.member, team.project["id"])
    for user in (team.member, team.assignee, team.outsider):
        assert client.delete(f"/api/tasks/{task['id']}", headers=user.headers).status_code == 403


# Search, filters, pagination
@pytest.fixture
def seeded(api, team):
    project_id = team.project["id"]
    specs = [
        ("Fix login bug", "High", "Todo"),
        ("Login page styling", "Low", "In Progress"),
        ("Write release notes", "Medium", "Todo"),
        ("Database backup", "High", "In Progress"),
        ("Update login docs", "High", "Todo"),
    ]
    for title, priority, status in specs:
        task = api.create_task(team.member, project_id, title=title, priority=priority)
        if status != "Todo":
            api.patch_task(team.member, task["id"], status=status)
    return team


def totals(client, user, **params) -> int:
    response = client.get("/api/tasks", params=params, headers=user.headers)
    assert response.status_code == 200, response.text
    return response.json()["data"]["total"]


def test_search_matches_title_and_description_case_insensitively(client, api, seeded):
    api.create_task(
        seeded.member, seeded.project["id"], title="Other", description="mentions LOGIN"
    )
    assert totals(client, seeded.member, search="login") == 4


def test_search_treats_wildcards_literally(client, api, team):
    api.create_task(team.member, team.project["id"], title="100% coverage")
    api.create_task(team.member, team.project["id"], title="1000 users")
    assert totals(client, team.member, search="100%") == 1
    assert totals(client, team.member, search="10_") == 0


def test_sorting_by_title(client, seeded):
    titles = [
        t["title"]
        for t in client.get(
            "/api/tasks",
            params={"sort_by": "title", "order": "asc"},
            headers=seeded.member.headers,
        ).json()["data"]["items"]
    ]
    assert titles == sorted(titles)
    assert titles[0] == "Database backup"


def test_filter_by_project(client, api, seeded):
    other = api.create_project(seeded.member, "Side project")
    api.create_task(seeded.member, other["id"], title="Side task")
    assert totals(client, seeded.member) == 6
    assert totals(client, seeded.member, project_id=other["id"]) == 1
    assert totals(client, seeded.member, project_id=seeded.project["id"]) == 5


def test_filter_by_status(client, seeded):
    assert totals(client, seeded.member, status="In Progress") == 2
    assert totals(client, seeded.member, status="Todo") == 3


def test_filter_by_priority(client, seeded):
    assert totals(client, seeded.member, priority="High") == 3


def test_combined_filters(client, seeded):
    assert totals(client, seeded.member, search="login", priority="High", status="Todo") == 2
    assert totals(client, seeded.member, project_id=seeded.project["id"], status="Completed") == 0


def test_invalid_filter_values_are_rejected(client, seeded):
    for params in ({"status": "Done"}, {"priority": "Urgent"}, {"page": 0}, {"limit": 500}):
        response = client.get("/api/tasks", params=params, headers=seeded.member.headers)
        assert response.status_code == 422


def test_pagination_metadata(client, seeded):
    response = client.get(
        "/api/tasks", params={"page": 2, "limit": 2}, headers=seeded.member.headers
    )
    data = response.json()["data"]
    assert (data["page"], data["limit"], data["total"], data["total_pages"]) == (2, 2, 5, 3)
    assert len(data["items"]) == 2
    last = client.get("/api/tasks", params={"page": 3, "limit": 2}, headers=seeded.member.headers)
    assert len(last.json()["data"]["items"]) == 1


def test_pages_do_not_overlap(client, seeded):
    seen = []
    for page in (1, 2, 3):
        response = client.get(
            "/api/tasks", params={"page": page, "limit": 2}, headers=seeded.member.headers
        )
        seen += [t["id"] for t in response.json()["data"]["items"]]
    assert len(seen) == len(set(seen)) == 5


def test_search_never_exposes_other_projects(client, api, seeded):
    stranger_project = api.create_project(seeded.outsider, "Secret")
    api.create_task(seeded.outsider, stranger_project["id"], title="Secret login plan")
    assert totals(client, seeded.member, search="secret") == 0
    assert totals(client, seeded.outsider, search="login") == 1


def test_project_task_list_requires_membership(client, seeded):
    url = tasks_url(seeded.project["id"])
    assert client.get(url, headers=seeded.outsider.headers).status_code == 403
    response = client.get(url, params={"priority": "High"}, headers=seeded.owner.headers)
    assert response.json()["data"]["total"] == 3


def test_assignee_me_filter(client, api, team):
    api.create_task(team.member, team.project["id"], assignee_id=team.assignee.id)
    api.create_task(team.member, team.project["id"])
    assert totals(client, team.assignee, assignee="me") == 1


# Dashboard
def test_dashboard_stats_respect_visibility(client, api, team):
    project_id = team.project["id"]
    api.create_task(team.member, project_id)
    done = api.create_task(team.member, project_id, assignee_id=team.assignee.id, **FULL_TASK)
    api.patch_task(team.assignee, done["id"], status="Completed")
    api.create_project(team.owner, "Empty project")

    other = api.create_project(team.outsider, "Hidden")
    api.create_task(team.outsider, other["id"])

    stats = client.get("/api/dashboard/stats", headers=team.owner.headers).json()["data"]
    assert stats["total_projects"] == 2
    assert stats["active_projects"] == 1
    assert stats["total_tasks"] == 2
    assert stats["completed_tasks"] == 1
    assert stats["pending_tasks"] == 1
    assert len(stats["recent_tasks"]) == 2

    member_stats = client.get("/api/dashboard/stats", headers=team.member.headers).json()["data"]
    assert member_stats["total_projects"] == 1
