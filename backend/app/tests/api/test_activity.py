"""Activity timeline and audit log: what gets recorded, who may read it, what is kept."""

import uuid

from sqlalchemy import select

from app.models import ActivityEvent
from app.tests.api.conftest import FULL_TASK, PASSWORD


def timeline(client, user, project_id, **params) -> dict:
    response = client.get(
        f"/api/projects/{project_id}/activity", params=params, headers=user.headers
    )
    assert response.status_code == 200, response.text
    return response.json()["data"]


def audit_log(client, user, project_id, **params):
    return client.get(f"/api/projects/{project_id}/audit-log", params=params, headers=user.headers)


def event_types(data: dict) -> list[str]:
    return [e["event_type"] for e in data["items"]]


def messages(data: dict) -> list[str]:
    return [e["message"] for e in data["items"]]


def my_events(client, user, **params) -> list[dict]:
    response = client.get("/api/audit/me", params=params, headers=user.headers)
    assert response.status_code == 200, response.text
    return response.json()["data"]["items"]


def fresh_login(client, user):
    response = client.post("/api/auth/login", json={"email": user.email, "password": PASSWORD})
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['data']['access_token']}"}


# Timeline: what is recorded
def test_project_setup_appears_in_the_timeline_newest_first(client, team):
    data = timeline(client, team.owner, team.project["id"])
    assert event_types(data) == ["member.added", "member.added", "project.created"]
    assert messages(data) == [
        "Owner added Assignee to the project",
        "Owner added Member to the project",
        "Owner created the project “Team Project”",
    ]
    assert data["total"] == 3


def test_task_lifecycle_is_recorded(client, api, team):
    project_id = team.project["id"]
    task = api.create_task(team.member, project_id, assignee_id=team.assignee.id, **FULL_TASK)
    assert api.patch_task(team.assignee, task["id"], status="In Progress").status_code == 200
    assert api.patch_task(team.assignee, task["id"], status="Completed").status_code == 200

    data = timeline(client, team.owner, project_id, limit=5)
    assert event_types(data) == [
        "task.status_changed",
        "task.status_changed",
        "task.assigned",
        "task.created",
        "member.added",
    ]
    assert messages(data)[:4] == [
        "Assignee moved “Complete task” from In Progress to Completed",
        "Assignee moved “Complete task” from Todo to In Progress",
        "Member assigned “Complete task” to Assignee",
        "Member created the task “Complete task”",
    ]
    moved = data["items"][0]
    assert moved["details"]["from"] == "In Progress" and moved["details"]["to"] == "Completed"
    assert moved["actor"]["id"] == team.assignee.id
    assert moved["target_type"] == "task" and moved["target_id"] == task["id"]


def test_task_edits_assignment_changes_and_noops(client, api, team):
    project_id = team.project["id"]
    task = api.create_task(team.member, project_id, title="Draft")
    before = timeline(client, team.owner, project_id)["total"]

    # Re-sending identical values changes nothing, so it records nothing
    assert (
        api.patch_task(team.member, task["id"], title="Draft", priority="Medium").status_code == 200
    )
    assert timeline(client, team.owner, project_id)["total"] == before

    api.patch_task(team.member, task["id"], title="Final", priority="High")
    api.patch_task(team.member, task["id"], assignee_id=team.assignee.id)
    api.patch_task(team.member, task["id"], assignee_id=None)

    items = timeline(client, team.owner, project_id)["items"]
    assert [e["event_type"] for e in items[:3]] == [
        "task.unassigned",
        "task.assigned",
        "task.updated",
    ]
    edited = items[2]
    assert sorted(edited["details"]["fields"]) == ["priority", "title"]
    assert edited["details"]["previous_title"] == "Draft"
    assert edited["message"] == "Member edited “Final” (renamed from “Draft”): title, priority"
    assert items[1]["details"]["assignee_name"] == "Assignee"
    assert items[0]["message"] == "Member unassigned “Final”"


def test_task_deletion_is_recorded(client, api, team):
    task = api.create_task(team.member, team.project["id"], title="Throwaway")
    assert client.delete(f"/api/tasks/{task['id']}", headers=team.owner.headers).status_code == 204
    latest = timeline(client, team.member, team.project["id"])["items"][0]
    assert latest["event_type"] == "task.deleted"
    assert latest["message"] == "Owner deleted the task “Throwaway”"


def test_project_update_is_recorded_only_when_something_changed(client, team):
    url = f"/api/projects/{team.project['id']}"
    same = {"name": "Team Project", "description": "Shared work"}
    assert client.put(url, json=same, headers=team.owner.headers).status_code == 200
    assert "project.updated" not in event_types(timeline(client, team.owner, team.project["id"]))

    renamed = {"name": "Renamed", "description": "Shared work"}
    assert client.put(url, json=renamed, headers=team.owner.headers).status_code == 200
    latest = timeline(client, team.owner, team.project["id"])["items"][0]
    assert latest["event_type"] == "project.updated"
    assert latest["message"] == "Owner updated the project details (renamed from “Team Project”)"


def test_removing_a_member_records_the_unassigned_tasks(client, api, team):
    project_id = team.project["id"]
    open_task = api.create_task(
        team.member, project_id, title="Open one", assignee_id=team.assignee.id
    )
    done = api.create_task(
        team.member, project_id, assignee_id=team.assignee.id, **{**FULL_TASK, "title": "Done"}
    )
    api.patch_task(team.assignee, done["id"], status="Completed")

    response = client.delete(
        f"/api/projects/{project_id}/members/{team.assignee.id}", headers=team.owner.headers
    )
    assert response.status_code == 204

    items = timeline(client, team.owner, project_id)["items"]
    assert items[0]["event_type"] == "member.removed"
    assert (
        items[0]["message"] == "Owner removed Assignee from the project and unassigned 1 open task"
    )
    assert items[1]["event_type"] == "task.unassigned"
    assert items[1]["target_id"] == open_task["id"]
    assert items[1]["message"] == "“Open one” was unassigned because Assignee left"


# Timeline: who may read it
def test_timeline_is_visible_to_members_only(client, team):
    project_id = team.project["id"]
    assert timeline(client, team.member, project_id)["total"] == 3
    assert (
        client.get(
            f"/api/projects/{project_id}/activity", headers=team.outsider.headers
        ).status_code
        == 403
    )
    unknown = client.get(f"/api/projects/{uuid.uuid4()}/activity", headers=team.owner.headers)
    assert unknown.status_code == 404
    assert client.get(f"/api/projects/{project_id}/activity").status_code == 401


def test_timeline_hides_security_metadata_from_members(client, team):
    event = timeline(client, team.member, team.project["id"])["items"][0]
    assert not {"ip_address", "request_id", "outcome", "category"} & set(event)


def test_timeline_pagination(client, api, team):
    project_id = team.project["id"]
    for index in range(5):
        api.create_task(team.member, project_id, title=f"Task {index}")
    first = timeline(client, team.owner, project_id, limit=4)
    assert (first["page"], first["limit"], first["total"], first["total_pages"]) == (1, 4, 8, 2)
    assert len(first["items"]) == 4
    second = timeline(client, team.owner, project_id, limit=4, page=2)
    seen = [e["id"] for e in first["items"] + second["items"]]
    assert len(seen) == len(set(seen)) == 8
    assert (
        client.get(
            f"/api/projects/{project_id}/activity",
            params={"limit": 500},
            headers=team.owner.headers,
        ).status_code
        == 422
    )


def test_timeline_is_isolated_per_project(client, api, team):
    other = api.create_project(team.owner, "Other project")
    api.create_task(team.owner, other["id"], title="Only in other")
    titles = " ".join(messages(timeline(client, team.owner, team.project["id"])))
    assert "Only in other" not in titles
    assert timeline(client, team.owner, other["id"])["total"] == 2


# Audit log: denials and access
def test_denied_attempts_land_in_the_owner_audit_log_not_the_timeline(client, team):
    project_id = team.project["id"]
    assert (
        client.put(
            f"/api/projects/{project_id}", json={"name": "Hijack"}, headers=team.member.headers
        ).status_code
        == 403
    )
    assert (
        client.get(f"/api/projects/{project_id}", headers=team.outsider.headers).status_code == 403
    )

    response = audit_log(client, team.owner, project_id, outcome="denied")
    assert response.status_code == 200
    denied = response.json()["data"]["items"]
    assert [(e["actor"]["name"], e["details"]["action"]) for e in denied] == [
        ("Outsider", "project:view"),
        ("Member", "project:update"),
    ]
    assert denied[1]["details"]["failed_conditions"] == ["is_project_owner"]
    assert denied[1]["event_type"] == "access.denied"
    assert denied[1]["outcome"] == "denied" and denied[1]["category"] == "audit"
    assert denied[1]["message"] == (
        "Member was denied “project:update”: Only the project owner can update this project"
    )

    assert "access.denied" not in event_types(timeline(client, team.owner, project_id))


def test_audit_log_is_owner_only_and_viewing_it_is_itself_audited(client, team):
    project_id = team.project["id"]
    assert audit_log(client, team.member, project_id).status_code == 403
    assert audit_log(client, team.outsider, project_id).status_code == 403
    assert audit_log(client, team.owner, project_id).status_code == 200

    actions = [
        e["details"]["action"]
        for e in audit_log(client, team.owner, project_id, event_type="access.denied").json()[
            "data"
        ]["items"]
    ]
    assert actions == ["project:view_audit", "project:view_audit"]


def test_audit_log_includes_the_timeline_events_too(client, api, team):
    api.create_task(team.member, team.project["id"], title="Visible everywhere")
    items = audit_log(client, team.owner, team.project["id"]).json()["data"]["items"]
    assert items[0]["event_type"] == "task.created" and items[0]["category"] == "activity"


def test_task_completion_denial_records_the_missing_fields(client, api, team):
    task = api.create_task(team.member, team.project["id"], assignee_id=team.assignee.id)
    assert api.patch_task(team.member, task["id"], status="Completed").status_code == 422

    items = audit_log(client, team.owner, team.project["id"], outcome="denied").json()["data"][
        "items"
    ]
    assert items[0]["details"]["action"] == "task:complete"
    assert items[0]["details"]["missing_fields"] == ["description", "due_date"]
    assert items[0]["target_type"] == "task" and items[0]["target_id"] == task["id"]


def test_denial_is_persisted_even_though_the_request_failed(client, db_session, team):
    before = db_session.scalar(
        select(ActivityEvent.id).where(ActivityEvent.event_type == "access.denied")
    )
    assert before is None
    client.delete(f"/api/projects/{team.project['id']}", headers=team.member.headers)
    row = db_session.scalar(
        select(ActivityEvent).where(ActivityEvent.event_type == "access.denied")
    )
    assert row is not None and str(row.actor_id) == team.member.id
    assert row.details["action"] == "project:delete"


def test_audit_events_carry_request_metadata(client, team):
    response = client.put(
        f"/api/projects/{team.project['id']}",
        json={"name": "Nope nope"},
        headers={**team.member.headers, "X-Request-ID": "trace-12345"},
    )
    assert response.status_code == 403
    event = audit_log(client, team.owner, team.project["id"], outcome="denied").json()["data"][
        "items"
    ][0]
    assert event["request_id"] == "trace-12345"
    assert event["ip_address"]


def test_audit_log_filters_and_validation(client, team):
    project_id = team.project["id"]
    client.put(f"/api/projects/{project_id}", json={"name": "No no"}, headers=team.member.headers)
    only_created = audit_log(client, team.owner, project_id, event_type="project.created")
    assert event_types(only_created.json()["data"]) == ["project.created"]
    assert audit_log(client, team.owner, project_id, outcome="maybe").status_code == 422


# Account security history
def test_my_security_events_cover_register_login_and_failures(client, api):
    user = api.register("Sam")
    client.post("/api/auth/login", json={"email": user.email, "password": "Wrong-pass1"})
    events = my_events(client, user)
    assert [e["event_type"] for e in events] == [
        "auth.login_failed",
        "auth.login",
        "auth.registered",
    ]
    failed = events[0]
    assert failed["outcome"] == "failure"
    assert failed["details"] == {"email": user.email}
    assert "Wrong-pass1" not in str(events)
    assert events[1]["message"] == "Sam signed in"


def test_my_security_events_are_private_to_the_caller(client, api, team):
    owner_events = my_events(client, team.owner)
    assert {e["actor"]["id"] for e in owner_events} == {team.owner.id}
    outsider_events = my_events(client, team.outsider)
    assert all(e["actor"]["id"] == team.outsider.id for e in outsider_events)
    # Timeline-only events (project created, members added) are not security events
    assert "project.created" not in [e["event_type"] for e in owner_events]


def test_logout_is_recorded(client, api):
    user = api.register("Leaver")
    assert client.post("/api/auth/logout", headers=user.headers).status_code == 200
    events = my_events(client, type("U", (), {"headers": fresh_login(client, user)})())
    assert events[1]["event_type"] == "auth.logout"


def test_failed_login_for_an_unknown_email_is_kept_without_an_actor(client, db_session):
    email = f"ghost-{uuid.uuid4().hex[:6]}@example.com"
    assert (
        client.post("/api/auth/login", json={"email": email, "password": "Whatever1"}).status_code
        == 401
    )
    row = db_session.scalar(
        select(ActivityEvent).where(ActivityEvent.details["email"].astext == email)
    )
    assert row is not None
    assert row.actor_id is None and row.outcome == "failure"


# Retention
def test_project_deletion_keeps_its_history(client, api, db_session, team):
    project_id = team.project["id"]
    api.create_task(team.member, project_id, title="Doomed task")
    assert (
        client.delete(f"/api/projects/{project_id}", headers=team.owner.headers).status_code == 204
    )

    db_session.expire_all()
    orphans = db_session.scalars(
        select(ActivityEvent).where(ActivityEvent.project_id.is_(None))
    ).all()
    kinds = {e.event_type for e in orphans}
    assert {"project.created", "task.created", "member.added", "project.deleted"} <= kinds

    deleted = next(e for e in orphans if e.event_type == "project.deleted")
    assert str(deleted.target_id) == project_id
    assert deleted.details == {"project_name": "Team Project", "deleted_tasks": 1}

    mine = my_events(client, team.owner)
    assert mine[0]["event_type"] == "project.deleted"
    assert mine[0]["message"] == "Owner deleted the project “Team Project”"
    assert (
        client.get(f"/api/projects/{project_id}/activity", headers=team.owner.headers).status_code
        == 404
    )
