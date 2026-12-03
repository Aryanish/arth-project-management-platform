"""Fixtures for API tests against a real PostgreSQL test database.

The schema is created once per session by running the Alembic migrations (the same
path production uses). Every test then runs inside an outer transaction that is rolled
back afterwards, so tests are isolated and leave no data behind.
"""

import uuid
from collections.abc import Generator
from dataclasses import dataclass
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.core.config import settings
from app.database.connection import get_db
from app.main import app

BACKEND_DIR = Path(__file__).resolve().parents[3]
PASSWORD = "Secret123"


def _test_database_url() -> str:
    url = settings.TEST_DATABASE_URL
    if not url:
        pytest.exit("TEST_DATABASE_URL must be set to run API tests", returncode=2)
    if make_url(url).database == make_url(settings.DATABASE_URL).database:
        pytest.exit("TEST_DATABASE_URL must point at a separate database", returncode=2)
    return url


@pytest.fixture(scope="session")
def engine():
    url = _test_database_url()
    alembic_cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    alembic_cfg.set_main_option("sqlalchemy.url", url.replace("%", "%%"))
    command.downgrade(alembic_cfg, "base")
    command.upgrade(alembic_cfg, "head")

    test_engine = create_engine(url)
    yield test_engine
    test_engine.dispose()


@pytest.fixture
def db_session(engine) -> Generator[Session, None, None]:
    connection = engine.connect()
    transaction = connection.begin()
    session = Session(
        bind=connection,
        join_transaction_mode="create_savepoint",
        autoflush=False,
        expire_on_commit=False,
    )
    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()


@pytest.fixture
def client(db_session: Session) -> Generator[TestClient, None, None]:
    app.dependency_overrides[get_db] = lambda: db_session
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@dataclass
class TestUser:
    __test__ = False

    id: str
    name: str
    email: str
    token: str

    @property
    def headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.token}"}


class Api:
    """Small helper that keeps test bodies focused on behaviour, not plumbing."""

    def __init__(self, client: TestClient) -> None:
        self.client = client

    def register(self, name: str = "User") -> TestUser:
        email = f"{name.lower()}-{uuid.uuid4().hex[:8]}@example.com"
        response = self.client.post(
            "/api/auth/register", json={"name": name, "email": email, "password": PASSWORD}
        )
        assert response.status_code == 201, response.text
        login = self.client.post("/api/auth/login", json={"email": email, "password": PASSWORD})
        assert login.status_code == 200, login.text
        data = login.json()["data"]
        return TestUser(id=data["user"]["id"], name=name, email=email, token=data["access_token"])

    def create_project(self, owner: TestUser, name: str = "Project", **extra) -> dict:
        response = self.client.post(
            "/api/projects", json={"name": name, **extra}, headers=owner.headers
        )
        assert response.status_code == 201, response.text
        return response.json()["data"]

    def add_member(self, owner: TestUser, project_id: str, member: TestUser) -> None:
        response = self.client.post(
            f"/api/projects/{project_id}/members",
            json={"email": member.email},
            headers=owner.headers,
        )
        assert response.status_code == 201, response.text

    def create_task(self, user: TestUser, project_id: str, **fields) -> dict:
        body = {"title": "A task", **fields}
        response = self.client.post(
            f"/api/projects/{project_id}/tasks", json=body, headers=user.headers
        )
        assert response.status_code == 201, response.text
        return response.json()["data"]

    def patch_task(self, user: TestUser, task_id: str, **fields):
        return self.client.patch(f"/api/tasks/{task_id}", json=fields, headers=user.headers)


@pytest.fixture
def api(client: TestClient) -> Api:
    return Api(client)


@dataclass
class Team:
    owner: TestUser
    member: TestUser
    assignee: TestUser
    outsider: TestUser
    project: dict


@pytest.fixture
def team(api: Api) -> Team:
    """A project owned by `owner` with two extra members and one non-member."""
    owner = api.register("Owner")
    member = api.register("Member")
    assignee = api.register("Assignee")
    outsider = api.register("Outsider")
    project = api.create_project(owner, "Team Project", description="Shared work")
    api.add_member(owner, project["id"], member)
    api.add_member(owner, project["id"], assignee)
    return Team(owner, member, assignee, outsider, project)


FULL_TASK = {
    "title": "Complete task",
    "description": "Has every required field",
    "priority": "High",
    "due_date": "2030-01-01T00:00:00Z",
}
