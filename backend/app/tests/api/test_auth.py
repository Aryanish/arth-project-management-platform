import jwt
import pytest

from app.core.config import settings
from app.core.security import create_access_token

REGISTER = "/api/auth/register"
LOGIN = "/api/auth/login"
ME = "/api/auth/me"


def test_health_check_reports_database(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["data"]["database"] == "connected"


def test_successful_registration_hides_password(client):
    response = client.post(
        REGISTER, json={"name": "Asha", "email": "Asha@Example.com", "password": "Secret123"}
    )
    assert response.status_code == 201
    body = response.json()
    assert body["success"] is True
    assert body["data"]["email"] == "asha@example.com"
    assert "password" not in body["data"] and "password_hash" not in body["data"]


def test_duplicate_email_registration_conflicts(client):
    payload = {"name": "Asha", "email": "dup@example.com", "password": "Secret123"}
    assert client.post(REGISTER, json=payload).status_code == 201
    response = client.post(REGISTER, json={**payload, "email": "DUP@example.com"})
    assert response.status_code == 409
    assert response.json()["success"] is False


@pytest.mark.parametrize(
    "payload,field",
    [
        ({"name": "Asha", "email": "not-an-email", "password": "Secret123"}, "email"),
        ({"name": "Asha", "email": "a@example.com", "password": "short1"}, "password"),
        ({"name": "Asha", "email": "a@example.com", "password": "onlyletters"}, "password"),
        ({"name": "Asha", "email": "a@example.com", "password": "12345678"}, "password"),
        ({"email": "a@example.com", "password": "Secret123"}, "name"),
        ({"name": "Asha", "password": "Secret123"}, "email"),
    ],
)
def test_registration_validation_errors(client, payload, field):
    response = client.post(REGISTER, json=payload)
    assert response.status_code == 422
    assert field in [error["field"] for error in response.json()["errors"]]


def test_successful_login_returns_token_and_user(client, api):
    user = api.register("Login")
    response = client.post(LOGIN, json={"email": user.email, "password": "Secret123"})
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["token_type"] == "bearer"
    assert data["user"]["email"] == user.email
    claims = jwt.decode(data["access_token"], settings.SECRET_KEY, algorithms=["HS256"])
    assert claims["sub"] == user.id
    assert {"exp", "iat", "jti"} <= claims.keys()
    assert "password" not in claims


def test_login_with_wrong_password_is_rejected(client, api):
    user = api.register("Login")
    response = client.post(LOGIN, json={"email": user.email, "password": "Wrong1234"})
    assert response.status_code == 401
    assert response.json()["message"] == "Invalid email or password"


def test_login_with_unknown_email_is_rejected(client):
    response = client.post(LOGIN, json={"email": "nobody@example.com", "password": "Secret123"})
    assert response.status_code == 401


def test_me_returns_current_user(client, api):
    user = api.register("Me")
    response = client.get(ME, headers=user.headers)
    assert response.status_code == 200
    assert response.json()["data"]["id"] == user.id


@pytest.mark.parametrize(
    "path,method",
    [
        ("/api/auth/me", "get"),
        ("/api/projects", "get"),
        ("/api/projects", "post"),
        ("/api/tasks", "get"),
        ("/api/dashboard/stats", "get"),
    ],
)
def test_protected_endpoints_require_token(client, path, method):
    response = getattr(client, method)(path)
    assert response.status_code == 401
    assert response.json()["message"] == "Authentication token is missing"


def test_invalid_jwt_is_rejected(client, api):
    user = api.register("Forger")
    forged = jwt.encode(
        {"sub": user.id, "jti": "x", "iat": 0, "exp": 9999999999, "type": "access"},
        "a-different-secret",
        algorithm="HS256",
    )
    response = client.get(ME, headers={"Authorization": f"Bearer {forged}"})
    assert response.status_code == 401
    assert response.json()["message"] == "Authentication token is invalid"


def test_non_access_token_type_is_rejected(client, api):
    user = api.register("Refresher")
    token = jwt.encode(
        {"sub": user.id, "jti": "y", "iat": 0, "exp": 9999999999, "type": "refresh"},
        settings.SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )
    response = client.get(ME, headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 401


def test_malformed_jwt_is_rejected(client):
    response = client.get(ME, headers={"Authorization": "Bearer not.a.jwt"})
    assert response.status_code == 401


def test_expired_jwt_is_rejected(client, api):
    user = api.register("Expired")
    token, _ = create_access_token(user.id, expires_minutes=-5)
    response = client.get(ME, headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 401
    assert response.json()["message"] == "Authentication token has expired"


def test_logout_revokes_the_token(client, api):
    user = api.register("Logout")
    assert client.post("/api/auth/logout", headers=user.headers).status_code == 200
    response = client.get(ME, headers=user.headers)
    assert response.status_code == 401
    assert response.json()["message"] == "Authentication token has been revoked"


def test_logout_only_revokes_the_current_session(client, api):
    user = api.register("Sessions")
    second = client.post(LOGIN, json={"email": user.email, "password": "Secret123"})
    second_headers = {"Authorization": f"Bearer {second.json()['data']['access_token']}"}
    client.post("/api/auth/logout", headers=user.headers)
    assert client.get(ME, headers=second_headers).status_code == 200
