# Requirements Checklist

Status values: Pending, In Progress, Completed. "Evidence" points to where each requirement is implemented or verified.

## Authentication

| Requirement | Status | Evidence |
| --- | --- | --- |
| User registration | Completed | `POST /api/auth/register`, `test_auth.py` |
| User login | Completed | `POST /api/auth/login`, `test_auth.py` |
| User logout | Completed | `POST /api/auth/logout` (jti revocation), `test_logout_revokes_the_token` |
| Password hashing | Completed | Argon2 via `pwdlib` in `app/core/security.py` |
| JWT generation | Completed | `create_access_token` (sub, iat, exp, jti, type) |
| JWT validation | Completed | `get_auth_context`; tests for forged, expired, malformed, wrong-type and revoked tokens |
| Protected APIs | Completed | `get_current_user` dependency on every non-auth router, `test_protected_endpoints_require_token` |

## Project Management

| Requirement | Status | Evidence |
| --- | --- | --- |
| Create project | Completed | `POST /api/projects`, creator becomes owner and member |
| View projects | Completed | `GET /api/projects`, `GET /api/projects/{id}` |
| Update project | Completed | `PUT /api/projects/{id}` (owner only) |
| Delete project | Completed | `DELETE /api/projects/{id}` (owner only, cascades) |
| Add project members | Completed | `POST /api/projects/{id}/members` by email or user ID |
| Remove project members | Completed | `DELETE /api/projects/{id}/members/{user_id}` |

## Task Management

| Requirement | Status | Evidence |
| --- | --- | --- |
| Create task | Completed | `POST /api/projects/{id}/tasks` |
| View tasks | Completed | `GET /api/tasks`, `GET /api/projects/{id}/tasks`, `GET /api/tasks/{id}` |
| Update task | Completed | `PUT` and `PATCH /api/tasks/{id}` |
| Delete task | Completed | `DELETE /api/tasks/{id}` |
| Search tasks | Completed | `search` (title and description, case-insensitive) |
| Filter by status | Completed | `status` query parameter |
| Filter by priority | Completed | `priority` query parameter |
| Paginate task listings | Completed | `page`, `limit`, with `total` and `total_pages` in the response |
| Assign tasks | Completed | `assignee_id` (must be a project member) |
| Update task status | Completed | Status dropdown on Task Details, `PATCH {status}` |

## Authorization (PBAC)

| Requirement | Status | Evidence |
| --- | --- | --- |
| Project visibility policy | Completed | `project:view` + `scopes.visible_project_ids`, `test_project_visibility` |
| Project update policy | Completed | `project:update`, `test_project_update` |
| Project deletion policy | Completed | `project:delete`, `test_project_delete` |
| Task creation policy | Completed | `task:create`, `test_task_creation` |
| Task update policy | Completed | `task:update`, `test_task_update` |
| Task deletion policy | Completed | `task:delete`, `test_task_delete` |
| Task completion policy | Completed | `task:complete`, `test_task_completion` |

## Frontend

| Requirement | Status | Evidence |
| --- | --- | --- |
| Registration page | Completed | `RegisterPage.jsx`, screenshot 01 |
| Login page | Completed | `LoginPage.jsx`, screenshot 02 |
| Dashboard | Completed | `DashboardPage.jsx`, screenshots 03, 07, 09 |
| Project listing | Completed | `ProjectsPage.jsx` |
| Project details | Completed | `ProjectDetailsPage.jsx`, screenshot 04 |
| Task details | Completed | `TaskDetailsPage.jsx`, screenshots 05, 06 |
| Forms and validation | Completed | Client validators + server field errors in every form |
| Loading and error states | Completed | `Spinner`/`PageLoader`, `ErrorAlert`, `EmptyState`, toasts |

## Engineering

| Requirement | Status | Evidence |
| --- | --- | --- |
| Database migrations | Completed | `backend/alembic/versions/0001_initial_schema.py`, applied on container start |
| REST APIs | Completed | See README API overview, `docs/openapi.json` |
| Centralized exception handling | Completed | `app/core/exceptions.py` |
| Logging | Completed | `app/core/logging.py` (request ID, method, path, status, duration), PBAC deny logs |
| Docker | Completed | `backend/Dockerfile`, `frontend/Dockerfile` |
| Docker Compose | Completed | `docker-compose.yml` (`docker compose up --build`) |
| Tests | Completed | 210 backend tests + browser workflow, see `docs/testing.md` |
| README | Completed | `README.md` |
| GitHub repository | In Progress | Meaningful local commit history; push to a remote is left to the author |

## Bonus

| Requirement | Status | Evidence |
| --- | --- | --- |
| Configurable PBAC policies | Completed | `backend/app/authorization/policies.yaml` + `policy_loader.py`, `test_policy_loader.py` |
| CI/CD pipeline | Completed | `.github/workflows/ci.yml` (lint, tests, build, Docker images) |
| Integration tests | Completed | API tests against real PostgreSQL + browser workflow against Docker Compose |
| Refresh tokens | Completed | `POST /api/auth/refresh`, rotation with reuse detection, `token_service.py`, `test_refresh_tokens.py`, silent refresh in `frontend/src/services/api.js` |
| Activity timeline | Completed | `GET /api/projects/{id}/activity`, `activity_events` table, `test_activity.py`, `ActivityTimeline.jsx` |
| Audit logging | Completed | `GET /api/projects/{id}/audit-log` (owner, policy `project:view_audit`), `GET /api/audit/me`, denied actions recorded by `enforce_audited` |
