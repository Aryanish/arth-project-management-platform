"""End-to-end checks of all seven mandatory PBAC policies through real HTTP requests.

Each policy is exercised with both an allowed and a denied caller, mirroring the
scenario table from the assignment.
"""

import pytest

from app.tests.api.conftest import FULL_TASK


def project_url(team) -> str:
    return f"/api/projects/{team.project['id']}"


# Policy 1: Project visibility
@pytest.mark.parametrize("who,expected", [("owner", 200), ("member", 200), ("outsider", 403)])
def test_project_visibility(client, team, who, expected):
    user = getattr(team, who)
    assert client.get(project_url(team), headers=user.headers).status_code == expected
    members = client.get(f"{project_url(team)}/members", headers=user.headers)
    assert members.status_code == expected


# Policy 2: Project update
@pytest.mark.parametrize("who,expected", [("owner", 200), ("member", 403), ("outsider", 403)])
def test_project_update(client, team, who, expected):
    user = getattr(team, who)
    response = client.put(project_url(team), json={"name": "Updated name"}, headers=user.headers)
    assert response.status_code == expected


# Policy 3: Project delete
@pytest.mark.parametrize("who,expected", [("owner", 204), ("member", 403), ("outsider", 403)])
def test_project_delete(client, team, who, expected):
    user = getattr(team, who)
    assert client.delete(project_url(team), headers=user.headers).status_code == expected


# Policy 4: Task creation
@pytest.mark.parametrize("who,expected", [("owner", 201), ("member", 201), ("outsider", 403)])
def test_task_creation(client, team, who, expected):
    user = getattr(team, who)
    response = client.post(
        f"{project_url(team)}/tasks", json={"title": "Policy task"}, headers=user.headers
    )
    assert response.status_code == expected


# Policy 5: Task update (creator OR assignee)
@pytest.mark.parametrize(
    "who,expected",
    [("member", 200), ("assignee", 200), ("owner", 403), ("outsider", 403)],
)
def test_task_update(api, team, who, expected):
    task = api.create_task(team.member, team.project["id"], assignee_id=team.assignee.id)
    response = api.patch_task(getattr(team, who), task["id"], title="Edited title")
    assert response.status_code == expected


# Policy 6: Task delete (Todo AND project owner)
@pytest.mark.parametrize(
    "status,who,expected",
    [
        ("Todo", "owner", 204),
        ("In Progress", "owner", 403),
        ("Completed", "owner", 403),
        ("Todo", "member", 403),
        ("Todo", "assignee", 403),
        ("Todo", "outsider", 403),
    ],
)
def test_task_delete(client, api, team, status, who, expected):
    task = api.create_task(
        team.member, team.project["id"], assignee_id=team.assignee.id, **FULL_TASK
    )
    if status != "Todo":
        assert api.patch_task(team.assignee, task["id"], status=status).status_code == 200
    response = client.delete(f"/api/tasks/{task['id']}", headers=getattr(team, who).headers)
    assert response.status_code == expected


# Policy 7: Task completion (assignee AND required information)
@pytest.mark.parametrize(
    "fields,expected",
    [
        ({**FULL_TASK, "assign": True}, 200),
        ({**FULL_TASK, "assign": False}, 422),
        ({**FULL_TASK, "description": None, "assign": True}, 422),
        ({**FULL_TASK, "due_date": None, "assign": True}, 422),
    ],
)
def test_task_completion(api, team, fields, expected):
    fields = dict(fields)
    assign = fields.pop("assign")
    if assign:
        fields["assignee_id"] = team.assignee.id
    task = api.create_task(team.member, team.project["id"], **fields)
    response = api.patch_task(team.member, task["id"], status="Completed")
    assert response.status_code == expected
    if expected == 422:
        assert response.json()["message"] == "This task cannot be marked as Completed yet"


def test_denied_responses_use_the_standard_error_envelope(client, team):
    response = client.put(
        project_url(team), json={"name": "Nope nope"}, headers=team.member.headers
    )
    body = response.json()
    assert body["success"] is False
    assert body["message"] == "Only the project owner can update this project"
    assert body["errors"] == [
        {
            "condition": "is_project_owner",
            "message": "Only the project owner can perform this action",
        }
    ]
