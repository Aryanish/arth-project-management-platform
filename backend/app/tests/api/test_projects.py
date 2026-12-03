import uuid

from app.tests.api.conftest import FULL_TASK


def test_create_project_makes_creator_owner_and_member(client, api):
    owner = api.register("Owner")
    response = client.post(
        "/api/projects", json={"name": "  Apollo  ", "description": "Moon"}, headers=owner.headers
    )
    assert response.status_code == 201
    project = response.json()["data"]
    assert project["name"] == "Apollo"
    assert project["owner"]["id"] == owner.id
    assert project["member_count"] == 1

    detail = client.get(f"/api/projects/{project['id']}", headers=owner.headers).json()["data"]
    assert [(m["user_id"], m["is_owner"]) for m in detail["members"]] == [(owner.id, True)]


def test_create_project_validates_input(client, api):
    owner = api.register("Owner")
    response = client.post("/api/projects", json={"name": " "}, headers=owner.headers)
    assert response.status_code == 422


def test_list_projects_returns_only_memberships(client, api, team):
    other_owner = api.register("Other")
    api.create_project(other_owner, "Private")

    names = [
        p["name"] for p in client.get("/api/projects", headers=team.member.headers).json()["data"]
    ]
    assert names == ["Team Project"]
    assert client.get("/api/projects", headers=team.outsider.headers).json()["data"] == []


def test_member_can_retrieve_project_with_permissions(client, team):
    response = client.get(f"/api/projects/{team.project['id']}", headers=team.member.headers)
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["member_count"] == 3
    assert data["permissions"] == {
        "can_update": False,
        "can_delete": False,
        "can_manage_members": False,
        "can_create_task": True,
        "can_view_audit": False,
    }


def test_owner_sees_owner_permissions(client, team):
    data = client.get(f"/api/projects/{team.project['id']}", headers=team.owner.headers).json()
    assert all(data["data"]["permissions"].values())


def test_non_member_cannot_access_project(client, team):
    response = client.get(f"/api/projects/{team.project['id']}", headers=team.outsider.headers)
    assert response.status_code == 403
    assert response.json()["success"] is False


def test_unknown_project_returns_404(client, team):
    response = client.get(f"/api/projects/{uuid.uuid4()}", headers=team.owner.headers)
    assert response.status_code == 404


def test_owner_can_update_project(client, team):
    response = client.put(
        f"/api/projects/{team.project['id']}",
        json={"name": "Renamed", "description": "New scope"},
        headers=team.owner.headers,
    )
    assert response.status_code == 200
    assert response.json()["data"]["name"] == "Renamed"


def test_non_owner_cannot_update_project(client, team):
    for user in (team.member, team.outsider):
        response = client.put(
            f"/api/projects/{team.project['id']}", json={"name": "Hijacked"}, headers=user.headers
        )
        assert response.status_code == 403


def test_owner_can_delete_project_and_its_tasks(client, api, team):
    task = api.create_task(team.member, team.project["id"])
    response = client.delete(f"/api/projects/{team.project['id']}", headers=team.owner.headers)
    assert response.status_code == 204
    assert (
        client.get(f"/api/projects/{team.project['id']}", headers=team.owner.headers).status_code
        == 404
    )
    assert client.get(f"/api/tasks/{task['id']}", headers=team.owner.headers).status_code == 404


def test_non_owner_cannot_delete_project(client, team):
    for user in (team.member, team.outsider):
        response = client.delete(f"/api/projects/{team.project['id']}", headers=user.headers)
        assert response.status_code == 403


def test_owner_can_add_member_by_email_and_by_id(client, api, team):
    by_email = api.register("ByEmail")
    by_id = api.register("ById")
    url = f"/api/projects/{team.project['id']}/members"

    response = client.post(url, json={"email": by_email.email.upper()}, headers=team.owner.headers)
    assert response.status_code == 201
    assert response.json()["data"]["user_id"] == by_email.id

    response = client.post(url, json={"user_id": by_id.id}, headers=team.owner.headers)
    assert response.status_code == 201

    members = client.get(url, headers=team.member.headers).json()["data"]
    assert {m["user_id"] for m in members} >= {by_email.id, by_id.id}


def test_add_member_rejects_duplicates_and_unknown_users(client, team):
    url = f"/api/projects/{team.project['id']}/members"
    duplicate = client.post(url, json={"email": team.member.email}, headers=team.owner.headers)
    assert duplicate.status_code == 409
    unknown = client.post(url, json={"email": "ghost@example.com"}, headers=team.owner.headers)
    assert unknown.status_code == 404
    both = client.post(
        url,
        json={"email": team.member.email, "user_id": team.member.id},
        headers=team.owner.headers,
    )
    assert both.status_code == 422


def test_non_owner_cannot_manage_members(client, team):
    url = f"/api/projects/{team.project['id']}/members"
    add = client.post(url, json={"email": team.outsider.email}, headers=team.member.headers)
    assert add.status_code == 403
    remove = client.delete(f"{url}/{team.assignee.id}", headers=team.member.headers)
    assert remove.status_code == 403


def test_owner_can_remove_member_who_then_loses_access(client, team):
    url = f"/api/projects/{team.project['id']}/members/{team.member.id}"
    assert client.delete(url, headers=team.owner.headers).status_code == 204
    response = client.get(f"/api/projects/{team.project['id']}", headers=team.member.headers)
    assert response.status_code == 403


def test_owner_cannot_be_removed(client, team):
    url = f"/api/projects/{team.project['id']}/members/{team.owner.id}"
    response = client.delete(url, headers=team.owner.headers)
    assert response.status_code == 400


def test_removing_non_member_returns_404(client, team):
    url = f"/api/projects/{team.project['id']}/members/{team.outsider.id}"
    assert client.delete(url, headers=team.owner.headers).status_code == 404


def test_removing_member_unassigns_open_tasks_but_keeps_completed_history(client, api, team):
    project_id = team.project["id"]
    open_task = api.create_task(team.member, project_id, assignee_id=team.assignee.id)
    done_task = api.create_task(team.member, project_id, assignee_id=team.assignee.id, **FULL_TASK)
    assert api.patch_task(team.assignee, done_task["id"], status="Completed").status_code == 200

    url = f"/api/projects/{project_id}/members/{team.assignee.id}"
    assert client.delete(url, headers=team.owner.headers).status_code == 204

    open_after = client.get(f"/api/tasks/{open_task['id']}", headers=team.owner.headers).json()
    done_after = client.get(f"/api/tasks/{done_task['id']}", headers=team.owner.headers).json()
    assert open_after["data"]["assignee"] is None
    assert done_after["data"]["assignee"]["id"] == team.assignee.id


def test_user_search_finds_registered_users(client, team):
    response = client.get("/api/users/search", params={"q": "assignee"}, headers=team.owner.headers)
    assert response.status_code == 200
    assert team.assignee.id in [u["id"] for u in response.json()["data"]]
    too_short = client.get("/api/users/search", params={"q": "a"}, headers=team.owner.headers)
    assert too_short.status_code == 422
