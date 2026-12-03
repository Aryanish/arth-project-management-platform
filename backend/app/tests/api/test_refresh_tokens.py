"""Refresh tokens: issue, rotation, reuse detection, expiry, revocation, storage."""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select, update

from app.core.config import settings
from app.core.security import decode_access_token, hash_refresh_token
from app.models import ActivityEvent, RefreshToken
from app.tests.api.conftest import PASSWORD

REFRESH = "/api/auth/refresh"
ME = "/api/auth/me"


def login(client, user) -> dict:
    response = client.post("/api/auth/login", json={"email": user.email, "password": PASSWORD})
    assert response.status_code == 200, response.text
    return response.json()["data"]


def bearer(access_token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {access_token}"}


def refresh(client, token: str):
    return client.post(REFRESH, json={"refresh_token": token})


def security_event_types(client, access_token: str) -> list[str]:
    response = client.get("/api/audit/me", headers=bearer(access_token))
    return [e["event_type"] for e in response.json()["data"]["items"]]


def test_login_issues_an_access_and_a_refresh_token(client, api):
    data = login(client, api.register("Rita"))
    assert data["token_type"] == "bearer"
    assert data["expires_in"] == settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
    assert data["refresh_expires_in"] == settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400
    assert len(data["refresh_token"]) >= 60
    assert data["refresh_token"] != data["access_token"]


def test_refresh_returns_new_working_tokens_and_rotates(client, api):
    first = login(client, api.register("Rita"))
    response = refresh(client, first["refresh_token"])
    assert response.status_code == 200, response.text
    second = response.json()["data"]

    assert second["refresh_token"] != first["refresh_token"]
    assert second["access_token"] != first["access_token"]
    assert second["user"]["email"] == first["user"]["email"]
    assert client.get(ME, headers=bearer(second["access_token"])).status_code == 200
    assert refresh(client, second["refresh_token"]).status_code == 200


def test_session_id_is_preserved_across_refreshes(client, api):
    first = login(client, api.register("Rita"))
    second = refresh(client, first["refresh_token"]).json()["data"]
    first_sid = decode_access_token(first["access_token"]).session_id
    assert first_sid
    assert decode_access_token(second["access_token"]).session_id == first_sid


def test_refresh_replaces_an_expired_access_token(client, api):
    from app.core.security import create_access_token

    user = api.register("Rita")
    session = login(client, user)
    expired, _ = create_access_token(user.id, expires_minutes=-5)
    assert client.get(ME, headers=bearer(expired)).status_code == 401
    renewed = refresh(client, session["refresh_token"]).json()["data"]
    assert client.get(ME, headers=bearer(renewed["access_token"])).status_code == 200


def test_reusing_a_rotated_token_revokes_the_whole_session(client, api, monkeypatch):
    monkeypatch.setattr(settings, "REFRESH_TOKEN_REUSE_GRACE_SECONDS", 0)
    user = api.register("Rita")
    first = login(client, user)
    second = refresh(client, first["refresh_token"]).json()["data"]

    replay = refresh(client, first["refresh_token"])
    assert replay.status_code == 401
    assert "already used" in replay.json()["message"]

    # The legitimate holder of the newest token is cut off too ...
    cut_off = refresh(client, second["refresh_token"])
    assert cut_off.status_code == 401
    assert cut_off.json()["message"] == "Refresh token has been revoked"
    # ... and so are the session's access tokens, immediately
    session_revoked = client.get(ME, headers=bearer(second["access_token"]))
    assert session_revoked.status_code == 401
    assert session_revoked.json()["message"] == "Authentication session has been revoked"

    # A new login still works, and the theft signal is in the user's security history
    again = login(client, user)
    assert client.get(ME, headers=bearer(again["access_token"])).status_code == 200
    assert "auth.refresh_reuse_detected" in security_event_types(client, again["access_token"])


def test_reuse_inside_the_grace_window_is_tolerated(client, api):
    first = login(client, api.register("Rita"))
    one = refresh(client, first["refresh_token"])
    two = refresh(client, first["refresh_token"])  # a second tab racing the first
    assert one.status_code == two.status_code == 200
    for response in (one, two):
        token = response.json()["data"]["access_token"]
        assert client.get(ME, headers=bearer(token)).status_code == 200
    assert one.json()["data"]["refresh_token"] != two.json()["data"]["refresh_token"]


def test_unknown_malformed_and_wrong_kind_tokens_are_rejected(client, api):
    session = login(client, api.register("Rita"))
    unknown = refresh(client, "x" * 64)
    assert unknown.status_code == 401
    assert unknown.json()["message"] == "Refresh token is invalid"
    assert refresh(client, session["access_token"]).status_code == 401  # JWT is not a refresh token
    assert client.post(REFRESH, json={"refresh_token": "short"}).status_code == 422
    assert client.post(REFRESH, json={}).status_code == 422
    # and a refresh token is not a bearer token
    assert client.get(ME, headers=bearer(session["refresh_token"])).status_code == 401


def test_expired_refresh_token_is_rejected(client, api, db_session):
    session = login(client, api.register("Rita"))
    db_session.execute(
        update(RefreshToken)
        .where(RefreshToken.token_hash == hash_refresh_token(session["refresh_token"]))
        .values(expires_at=datetime.now(UTC) - timedelta(minutes=1))
    )
    response = refresh(client, session["refresh_token"])
    assert response.status_code == 401
    assert response.json()["message"] == "Refresh token has expired"


def test_logout_ends_the_refresh_session(client, api):
    session = login(client, api.register("Rita"))
    assert (
        client.post("/api/auth/logout", headers=bearer(session["access_token"])).status_code == 200
    )
    response = refresh(client, session["refresh_token"])
    assert response.status_code == 401
    assert response.json()["message"] == "Refresh token has been revoked"


def test_logging_out_one_session_leaves_the_others_alone(client, api):
    user = api.register("Rita")
    laptop, phone = login(client, user), login(client, user)
    client.post("/api/auth/logout", headers=bearer(laptop["access_token"]))
    assert refresh(client, laptop["refresh_token"]).status_code == 401
    survivor = refresh(client, phone["refresh_token"])
    assert survivor.status_code == 200
    assert client.get(ME, headers=bearer(phone["access_token"])).status_code == 200


def test_only_a_hash_of_the_refresh_token_is_stored(client, api, db_session):
    session = login(client, api.register("Rita"))
    hashes = db_session.scalars(select(RefreshToken.token_hash)).all()
    assert session["refresh_token"] not in hashes
    assert hash_refresh_token(session["refresh_token"]) in hashes
    assert all(len(h) == 64 for h in hashes)


def test_successful_refreshes_are_audited(client, api):
    session = login(client, api.register("Rita"))
    renewed = refresh(client, session["refresh_token"]).json()["data"]
    assert security_event_types(client, renewed["access_token"])[0] == "auth.token_refreshed"


def test_rejected_refreshes_are_audited(client, api, db_session):
    user = api.register("Rita")
    session = login(client, user)

    refresh(client, "x" * 64)  # unknown token: nobody to attribute it to
    db_session.execute(
        update(RefreshToken)
        .where(RefreshToken.token_hash == hash_refresh_token(session["refresh_token"]))
        .values(expires_at=datetime.now(UTC) - timedelta(minutes=1))
    )
    refresh(client, session["refresh_token"])  # expired token: attributed to its owner

    rejected = db_session.scalars(
        select(ActivityEvent)
        .where(ActivityEvent.event_type == "auth.refresh_rejected")
        .order_by(ActivityEvent.created_at)
    ).all()
    assert [(e.details["reason"], str(e.actor_id) if e.actor_id else None) for e in rejected] == [
        ("unknown_token", None),
        ("expired", user.id),
    ]
    assert all(e.outcome == "failure" for e in rejected)


@pytest.mark.parametrize("body", [{"refresh_token": "a" * 600}, {"refresh_token": None}])
def test_refresh_validates_the_request_body(client, body):
    assert client.post(REFRESH, json=body).status_code == 422
