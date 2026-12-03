# ARTH Project Management Platform

A lightweight, Jira/Trello-inspired project management platform. Teams create projects, invite members, and plan work as tasks with assignees, priorities, statuses and due dates. All access decisions are made by a centralized **Policy-Based Access Control (PBAC)** engine.

- **Backend**: FastAPI · SQLAlchemy 2 · Alembic · PostgreSQL 16 · JWT
- **Frontend**: React 19 · Vite · React Router · Axios · Tailwind CSS
- **Ops**: Docker · Docker Compose · Pytest · Ruff · ESLint

```bash
docker compose up --build      # then open http://localhost:3000
```

![Project details as the owner](docs/screenshots/04-project-details-owner.png)

---

## Contents

1. [Project overview](#1-project-overview)
2. [Technology stack](#2-technology-stack)
3. [Architecture overview](#3-architecture-overview)
4. [Database schema](#4-database-schema)
5. [PBAC implementation](#5-pbac-implementation)
6. [Running with Docker](#6-running-with-docker)
7. [Local development setup](#7-local-development-setup)
8. [Environment variables](#8-environment-variables)
9. [API documentation](#9-api-documentation)
10. [Testing](#10-testing)
11. [Assumptions and trade-offs](#11-assumptions-and-trade-offs)
12. [Repository structure](#12-repository-structure)
13. [Screenshots](#13-screenshots)

---

## 1. Project overview

**What it does.** Users register and sign in, create projects, and add other registered users as members. Inside a project, members create tasks and assign them to teammates, then move them through `Todo → In Progress → Completed`. A dashboard summarizes everything the user has access to.

**Why it exists.** It was built for the ARTH Full Stack Engineer assignment. The goal is to show production-minded engineering: clean layering, a real authorization model instead of scattered `if` checks, a normalized relational schema, consistent REST APIs, tests and containerization.

**Who it's for.** Small teams that need a simple shared board for projects and tasks, where project owners control membership and project settings, and contributors manage their own work.

**Major features**

- JWT authentication: registration, login, logout with server-side token revocation, and protected APIs. Passwords are hashed with Argon2.
- Short-lived access tokens (15 minutes) plus rotating refresh tokens (7 days) with reuse detection. The SPA renews the session silently.
- A project activity timeline for members and an audit log (including denied actions, IP and request ID) for the project owner. Every user also has an account activity page.
- Projects: create, view, update and delete, with owner-managed membership (add by email search, remove).
- Tasks: create, view, update (PUT and PATCH) and delete, plus assignees, priorities, statuses and due dates.
- Search (title and description), filters (status, priority, project, assigned to me, due-date range), sorting and pagination.
- Four task views, remembered per user and kept in the URL (`?view=`): a **Board** (Kanban with drag and drop between Todo / In Progress / Completed), a classic **List** table, a **Cards** grid and a month **Calendar** (drag a task to another day to reschedule it, or onto *Unscheduled* to clear the date).
- Task list responses carry per-task `permissions`, so the UI disables dragging on cards the caller cannot edit. The server still enforces every move; a denied drop is rolled back with a toast.
- Dashboard: total, active, completed and pending counts, plus recent projects and tasks.
- A centralized PBAC engine (`authorize(user, action, resource)`) implementing all seven mandatory policies, with the rules declared in a validated YAML file.
- Responsive glassmorphism UI with 3D depth effects and **light, dark and system themes** (no flash on load), client and server validation, skeleton loading, empty and error states, and toasts. Controls reflect the caller's permissions.
- Swagger/OpenAPI docs, a Postman collection, 210 backend tests, a browser end-to-end workflow, one-command Docker setup, and GitHub Actions CI.

## 2. Technology stack

| Layer | Technology | Why |
| --- | --- | --- |
| Language | Python 3.12, JavaScript (ES2022) | |
| API | **FastAPI** 0.115, Uvicorn | Typed request validation, automatic OpenAPI docs, dependency injection for auth and DB sessions |
| ORM / migrations | **SQLAlchemy** 2.0 (sync, psycopg 3), **Alembic** | Mature, explicit SQL control; versioned schema migrations |
| Validation | **Pydantic** v2, pydantic-settings | Request and response schemas; environment-based configuration |
| Auth | **JWT** (PyJWT, HS256), pwdlib **Argon2** | Stateless tokens with revocable `jti`; a modern password hash |
| Database | **PostgreSQL** 16 | Relational integrity, native enums, partial and functional indexing headroom |
| Frontend | **React.js** 19, Vite 6, React Router 7, Axios | Fast dev server and build; a small, conventional SPA stack |
| Styling | Tailwind CSS 4 | Consistent responsive UI without a component library |
| Testing | **Pytest**, httpx `TestClient`, playwright-core | Unit, API (against real Postgres) and browser workflow tests |
| Quality | Ruff (lint + format), ESLint | |
| Containers | **Docker**, Docker Compose, Nginx | Reproducible stack; Nginx serves the SPA and proxies the API |

## 3. Architecture overview

```mermaid
flowchart LR
    Browser["Browser (React SPA)"] -->|":3000"| Nginx["frontend container<br/>Nginx: static build + /api proxy"]
    Nginx -->|"/api, /docs"| Api["backend container<br/>FastAPI"]
    Api --> Db[("db container<br/>PostgreSQL 16 + pgdata volume")]
```

**Frontend.**
- A single-page app. `services/` wraps Axios: it attaches the bearer token, unwraps the response envelope and normalizes errors into an `ApiError`.
- `context/AuthProvider` restores the session via `/auth/me` and handles global 401s.
- Pages load data through small hooks (`useAsync`, `useTaskList`). Route guards keep anonymous users out of the app and signed-in users out of the login and register pages.

**Backend.** The backend is layered as routers, then services, then the authorization layer and models:
- **Routers** handle only HTTP concerns: paths, status codes and schemas.
- **Services** hold the business rules and transactions.
- The **authorization layer** makes every access decision.
- **Models** map tables.
- Cross-cutting pieces live in `app/core`: settings, structured request logging with a request ID, an exception hierarchy with centralized handlers, and JWT and password helpers.

**Database.** PostgreSQL holds four domain tables plus `revoked_tokens`, `refresh_tokens` and `activity_events`, all managed by Alembic. The backend container applies migrations automatically on start.

**Authentication workflow.**
1. `POST /auth/login` verifies the Argon2 hash and returns a signed access JWT (`sub`, `iat`, `exp`, `jti`, `sid`, `type`, 15 minutes) and an opaque refresh token (7 days).
2. The SPA stores both and sends `Authorization: Bearer <access token>`.
3. On each request, `get_current_user` validates the signature, expiry and type, rejects revoked `jti`s and revoked sessions (`sid`), and loads the user.
4. On a 401 the SPA calls `POST /auth/refresh` once (shared by all concurrent requests), stores the new pair and retries the failed request. Each refresh **rotates** the refresh token. Presenting an already-used token revokes the whole session and is audited.
5. `POST /auth/logout` revokes the access token's `jti` and the whole session.

**Authorization workflow.** Services build an immutable snapshot of the resource and call `enforce(user, action, resource)`. Details are in [section 5](#5-pbac-implementation).

**API integration.**
- Every response uses one envelope: `{ "success": true, "message": "...", "data": ... }` on success, or `{ "success": false, "message": "...", "errors": [...] }` on failure.
- In Docker, the browser calls the same origin (`/api`) and Nginx proxies to the backend. In development, Vite's proxy does the same, so no CORS configuration is needed in either mode.

More detail, including the request lifecycle, layer rules and frontend structure, is in [`docs/architecture.md`](docs/architecture.md).

## 4. Database schema

```mermaid
erDiagram
    users ||--o{ projects : "owns"
    users ||--o{ project_members : "belongs to"
    projects ||--o{ project_members : "has"
    projects ||--o{ tasks : "contains"
    users ||--o{ tasks : "creates"
    users ||--o{ tasks : "is assigned"
    users ||--o{ refresh_tokens : "has sessions"
    users ||--o{ activity_events : "acts in"
    projects ||--o{ activity_events : "records"
```

| Table | Key columns | Constraints and notes |
| --- | --- | --- |
| `users` | `id` (UUID), `name`, `email`, `password_hash`, timestamps | `email` unique and indexed; the password is never returned by the API |
| `projects` | `id`, `name`, `description`, `owner_id`, timestamps | `owner_id → users` **RESTRICT**, indexed |
| `project_members` | `id`, `project_id`, `user_id`, `joined_at` | `UNIQUE(project_id, user_id)`; both FKs **CASCADE**; indexed |
| `tasks` | `id`, `project_id`, `title`, `description`, `created_by`, `assignee_id`, `priority`, `status`, `due_date`, timestamps | `project_id` **CASCADE**; `created_by` **RESTRICT**; `assignee_id` **SET NULL** (nullable); `priority`/`status` are PostgreSQL enums; FKs, status and priority indexed |
| `revoked_tokens` | `jti` (PK), `expires_at`, `revoked_at` | Logout blacklist; expired rows are pruned |
| `refresh_tokens` | `id`, `user_id`, `family_id` (the session), `token_hash`, `expires_at`, `rotated_at`, `revoked_at` | Only the SHA-256 hash of the opaque token is stored; `user_id` **CASCADE**; `token_hash` unique |
| `activity_events` | `id`, `created_at`, `category` (`activity`/`audit`), `event_type`, `outcome`, `actor_id`, `project_id`, `target_type`, `target_id`, `details` (JSONB), `request_id`, `ip_address` | One table behind the timeline and the audit log. `actor_id` and `project_id` are **SET NULL**, so history survives deleted users and projects |

**Relationships.**
- A user **owns** many projects (one owner per project).
- Users and projects are **many-to-many** through `project_members`. The owner always has a membership row too.
- A project **contains** many tasks.
- Each task has one **creator** and at most one **assignee**, and both are users.
- Enum values: status is `Todo`, `In Progress` or `Completed`; priority is `Low`, `Medium` or `High`.

## 5. PBAC implementation

### Why PBAC

The assignment's rules depend on **relationships and resource state**, not on a global role. For example, "the owner of *this* project", "the creator or assignee of *this* task", or "this task is still Todo". A user is an owner in one project and a plain member in another, so a role on the user (RBAC) can't express that. PBAC evaluates each request as `(subject, action, resource) → allow/deny`, which maps directly onto the spec, and keeps every rule in one auditable place.

### How the central authorization layer works

Everything lives in `backend/app/authorization/`:

| File | Role |
| --- | --- |
| `actions.py` | The `Action` enum: `project:view`, `project:update`, `project:delete`, `project:manage_members`, `task:create`, `task:view`, `task:update`, `task:delete`, `task:complete` |
| `resources.py` | Immutable snapshots: `ProjectResource(id, owner_id, member_ids)` and `TaskResource(..., project, created_by, assignee_id, status, title, description, priority, due_date)` |
| `conditions.py` | Named, pure predicates with failure messages (`is_project_member`, `is_project_owner`, `is_task_creator`, `is_task_assignee`, `task_status_is_todo`, `task_has_assignee`, `task_required_fields_complete`) |
| `policies.yaml` | **The policies, as configuration.** Each binds an action to a **rule tree** of conditions combined with `all` / `any` |
| `policy_loader.py` | Parses and strictly validates `policies.yaml` at startup |
| `policy_engine.py` | `PolicyEngine` with `authorize()` (returns a `Decision`) and `enforce()` (raises on deny) |
| `resource_loader.py` | The only place that queries membership to build snapshots |
| `scopes.py` | `visible_project_ids(user)`, the list-query equivalent of `project:view` |

**The decision process for one request.** Take `DELETE /api/tasks/{id}` as an example:

1. The router authenticates the user and calls `task_service.delete_task`.
2. The service loads the task (404 if missing), and `resource_loader` builds a `TaskResource` containing the project's owner and member IDs.
3. `enforce(user, Action.TASK_DELETE, resource)` looks up the policy registered for `task:delete`. **If there's no policy for an action, it's denied by default.**
4. The engine evaluates the rule tree `all_of(task_status_is_todo, is_project_owner)`:
   - `Check` passes or returns a failure `{condition, message}`.
   - `AllOf` collects every child's failures.
   - `AnyOf` passes as soon as one child passes.
5. No failures means `Decision(allowed=True)`, and the service deletes the task. Otherwise the deny is logged (`user, action, resource, failed conditions`) and raised.

Policies never touch the database. They are pure functions of the snapshot, so all of them are unit-tested without Postgres (`tests/unit/test_policies.py`).

**For list endpoints**, checking a policy row by row doesn't scale. Instead, every list query (projects, tasks, dashboard) is filtered through `visible_project_ids`, which encodes the same membership rule as `project:view`.

**The UI never re-implements rules.** `GET /projects/{id}` and `GET /tasks/{id}` return a `permissions` object (`can_update`, `can_delete`, `can_manage_members`, `can_complete`, …) computed by calling `authorize()` for each action. The frontend shows or disables controls from it, and the API still enforces every call.

### The seven mandatory policies

| # | Policy (spec) | Action | Rule | On deny |
| --- | --- | --- | --- | --- |
| 1 | Users only view projects they are members of | `project:view` (and `task:view`) | `is_project_member` | 403; lists are filtered by membership |
| 2 | Only the owner updates a project | `project:update` | `is_project_owner` | 403 |
| 3 | Only the owner deletes a project | `project:delete` | `is_project_owner` | 403 |
| 4 | Only members create tasks | `task:create` | `is_project_member` | 403 |
| 5 | Task update if creator **or** assignee | `task:update` | `is_project_member AND (is_task_creator OR is_task_assignee)` | 403 |
| 6 | Task delete if status is Todo **and** user is owner | `task:delete` | `task_status_is_todo AND is_project_owner` | 403 |
| 7 | Completed only with an assignee **and** required info | `task:complete` | `task_has_assignee AND task_required_fields_complete` | 422 with `missing_fields` |

How policy 7 is applied:
- On every update (PUT or PATCH), the service builds the **proposed** task state, `current.with_changes(**changes)`.
- If the proposed status is `Completed`, it enforces `task:complete` against that proposed state.
- This means a user can fill in the missing fields and complete the task in a single request.
- It also means a Completed task can't later have its required information removed.

Two owner-only policies are added beyond the seven: `project:manage_members`, and `project:view_audit` (read the project's audit log).

### Configurable policies (YAML)

None of the rules above are hardcoded. They are declared in [`backend/app/authorization/policies.yaml`](backend/app/authorization/policies.yaml), and the engine loads them at startup:

```yaml
task:update:
  resource: task
  rule:
    all:
      - is_project_member
      - any: [is_task_creator, is_task_assignee]
  description: The task creator or assignee can update the task
  deny_message: Only the task creator or the assignee can update this task
```

- **Changing a rule is a configuration change.** For example, letting every member edit project details is just `rule: is_project_member` under `project:update`, with no code edits.
- **New building blocks still need code.** A new condition is one Python function added to the condition registry, and new actions are added to the `Action` enum.
- **Alternate files.** `PBAC_POLICY_FILE` can point the engine at a different file, for example one per deployment.

The loader is deliberately strict, because a silently wrong authorization file is worse than a crash. The application **refuses to start** if the file:
- leaves any action without a policy, or defines one twice
- references an unknown action or condition
- uses a task-only condition (such as `is_task_creator`) on a project policy
- has an empty or malformed `all`/`any` block, an invalid `deny_kind`, or unknown keys

The error message points at the exact entry, for example `policies.task:update.rule.all[1].any[1]: unknown condition 'is_reviewer'`. The loader and every validation rule are covered by `tests/unit/test_policy_loader.py`, and the existing policy tests run against the YAML-loaded engine.

### How unauthorized requests are handled

| Situation | Status | Example `message` |
| --- | --- | --- |
| Missing, invalid, expired or revoked token or session | **401** (with a `WWW-Authenticate: Bearer` header) | `Authentication token has expired` |
| Policy denies a permission | **403** | `Only the project owner can update this project` |
| Policy denies because of the task's state (completion) | **422** | `This task cannot be marked as Completed yet` |
| Resource doesn't exist | **404** | `Task not found` |

A 403 body lists the failed conditions, for example:

```json
{
  "success": false,
  "message": "Only the project owner can update this project",
  "errors": [{ "condition": "is_project_owner", "message": "Only the project owner can perform this action" }]
}
```

Completion denials include the exact fields still missing, for example `{"condition": "task_required_fields_complete", "missing_fields": ["description", "due_date"], ...}`. The UI shows them inline.

## 6. Running with Docker

**Prerequisites:** Docker with the Compose plugin.

```bash
git clone <repository-url> arth-project-management-platform
cd arth-project-management-platform
docker compose up --build
```

That single command builds and starts three containers. Without a `.env` file it uses local-only defaults.

| Service | What it does | Host URL |
| --- | --- | --- |
| `frontend` | Nginx serving the React build and proxying `/api`, `/docs`, `/redoc` | **http://localhost:3000** |
| `backend` | FastAPI; runs `alembic upgrade head`, then Uvicorn | http://localhost:8000 (Swagger: http://localhost:8000/docs) |
| `db` | PostgreSQL 16 with a healthcheck; data in the `pgdata` volume | not published to the host |

The startup order is enforced with healthchecks: `db` must be healthy before `backend` starts, and `backend` must be healthy before `frontend` starts.

**Expected URLs**
- Application: http://localhost:3000. Register a user to get started; there are no seeded accounts.
- Swagger UI: http://localhost:3000/docs or http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc
- Health: http://localhost:8000/api/health

**Customizing.** For anything beyond a local trial, copy the template and set real values:

```bash
cp .env.example .env
python -c "import secrets; print(secrets.token_urlsafe(64))"   # paste as SECRET_KEY
docker compose up --build
```

With `ENVIRONMENT=production` (the template's value), the backend **refuses to start** unless `SECRET_KEY` is a random value of at least 32 characters. `FRONTEND_HOST_PORT` and `BACKEND_HOST_PORT` let you move the published ports if 3000 or 8000 are taken.

**Useful commands**

```bash
docker compose logs -f backend                         # API logs (request IDs, PBAC denies)
docker compose exec db psql -U arth -d arth_pm         # inspect the database
docker compose down                                    # stop (data is kept in the pgdata volume)
docker compose down -v                                 # stop and delete all data
```

> Postgres reads its credentials only when the volume is first created. If you change `POSTGRES_*` values after the first run, use `docker compose down -v` to start fresh.

## 7. Local development setup

**Prerequisites:** Python 3.12, Node.js 20+, PostgreSQL 16 (local install or container).

### 7.1 PostgreSQL

Any PostgreSQL 16 works. The quickest option is a throwaway container:

```bash
docker run -d --name arth-dev-db -p 5432:5432 \
  -e POSTGRES_USER=arth -e POSTGRES_PASSWORD=arth -e POSTGRES_DB=arth_pm postgres:16-alpine
docker exec arth-dev-db createdb -U arth arth_pm_test     # separate database for tests
```

### 7.2 Backend

```bash
cd backend
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env              # then edit DATABASE_URL / TEST_DATABASE_URL / SECRET_KEY
alembic upgrade head              # create the schema
uvicorn app.main:app --reload     # http://localhost:8000, Swagger at /docs
```

### 7.3 Frontend

```bash
cd frontend
npm ci
cp .env.example .env              # defaults work: /api is proxied to localhost:8000
npm run dev                       # http://localhost:5173
```

`npm run build` produces the production bundle in `frontend/dist`, and `npm run lint` runs ESLint.

## 8. Environment variables

The repository only ever contains placeholder values. Real `.env` files are git-ignored.

**Backend** (`backend/.env.example`; in Docker these are set by `docker-compose.yml`)

| Variable | Required | Default | Description |
| --- | --- | --- | --- |
| `DATABASE_URL` | yes | `postgresql+psycopg://arth:arth@localhost:5432/arth_pm` | SQLAlchemy URL (psycopg 3 driver) |
| `TEST_DATABASE_URL` | for tests | none | A separate, disposable database. Tests refuse to run against `DATABASE_URL` |
| `SECRET_KEY` | yes | placeholder | HS256 signing key. Must be at least 32 random characters when `ENVIRONMENT=production` |
| `JWT_ALGORITHM` | no | `HS256` | JWT signing algorithm |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | no | `15` | Access token lifetime |
| `REFRESH_TOKEN_EXPIRE_DAYS` | no | `7` | Refresh token lifetime (sliding: each rotation issues a fresh one) |
| `REFRESH_TOKEN_REUSE_GRACE_SECONDS` | no | `10` | A just-rotated refresh token is tolerated for this long, so two browser tabs refreshing together don't log the user out |
| `PBAC_POLICY_FILE` | no | `app/authorization/policies.yaml` | Policy file loaded by the PBAC engine at startup |
| `ENVIRONMENT` | no | `development` | `development`, `production` or `test` |
| `LOG_LEVEL` | no | `INFO` | Python logging level |
| `CORS_ALLOWED_ORIGINS` | no | `http://localhost:3000,http://localhost:5173` | Comma-separated list (or JSON array) of browser origins |

**Frontend** (`frontend/.env.example`, read at build time by Vite)

| Variable | Default | Description |
| --- | --- | --- |
| `VITE_API_BASE_URL` | `/api` | Base URL the browser uses for the API |
| `VITE_DEV_PROXY_TARGET` | `http://localhost:8000` | Where `npm run dev` proxies `/api` |

**Docker Compose** (root `.env.example`, all optional)

| Variable | Default | Description |
| --- | --- | --- |
| `POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_DB` | `arth` / `arth` / `arth_pm` | Database credentials; also used to build the backend `DATABASE_URL` |
| `SECRET_KEY`, `ENVIRONMENT`, `LOG_LEVEL`, `JWT_ALGORITHM`, `ACCESS_TOKEN_EXPIRE_MINUTES`, `REFRESH_TOKEN_EXPIRE_DAYS`, `REFRESH_TOKEN_REUSE_GRACE_SECONDS`, `CORS_ALLOWED_ORIGINS` | see above | Passed through to the backend |
| `FRONTEND_HOST_PORT` / `BACKEND_HOST_PORT` | `3000` / `8000` | Published host ports |

## 9. API documentation

- **Swagger UI**: http://localhost:8000/docs (or http://localhost:3000/docs through Nginx). Use **Authorize** with a token from `/api/auth/login`.
- **OpenAPI spec**: [`docs/openapi.json`](docs/openapi.json)
- **Postman**: import [`docs/postman/ARTH.postman_collection.json`](docs/postman/ARTH.postman_collection.json). It includes example requests for the authentication (including refresh), project, membership, task, dashboard and activity APIs. Test scripts save the tokens and the created project, task and member IDs, so you can run the requests top to bottom.

All endpoints are prefixed with `/api`. Everything except health, register, login and refresh requires `Authorization: Bearer <token>`.

| Method | Endpoint | Description | Success |
| --- | --- | --- | --- |
| GET | `/health` | Service and database health | 200 |
| POST | `/auth/register` | Register (`name`, `email`, `password`) | 201 |
| POST | `/auth/login` | Log in; returns `access_token`, `expires_in`, `refresh_token`, `refresh_expires_in`, `user` | 200 |
| POST | `/auth/refresh` | Exchange a refresh token for a new access and refresh token (rotation) | 200 |
| POST | `/auth/logout` | Revoke the current token and its session | 200 |
| GET | `/auth/me` | Current user | 200 |
| GET | `/users/search?q=` | Find users by name or email (≥ 3 chars, max 10) to add as members | 200 |
| POST | `/projects` | Create a project (caller becomes owner and member) | 201 |
| GET | `/projects` | Projects the caller is a member of, with member and task counts | 200 |
| GET | `/projects/{id}` | Project with members, task-status summary and caller permissions | 200 |
| PUT | `/projects/{id}` | Update name and description (owner) | 200 |
| DELETE | `/projects/{id}` | Delete the project, its memberships and tasks (owner) | 204 |
| GET | `/projects/{id}/members` | List members | 200 |
| POST | `/projects/{id}/members` | Add a member by `email` or `user_id` (owner) | 201 |
| DELETE | `/projects/{id}/members/{user_id}` | Remove a member (owner) | 204 |
| POST | `/projects/{id}/tasks` | Create a task (members) | 201 |
| GET | `/projects/{id}/tasks` | A project's tasks with search, filters and pagination | 200 |
| GET | `/tasks` | Tasks across all visible projects | 200 |
| GET | `/tasks/{id}` | Task with caller permissions | 200 |
| PUT | `/tasks/{id}` | Replace editable fields (`title`, `priority`, `status` required) | 200 |
| PATCH | `/tasks/{id}` | Partial update, e.g. `{"status": "In Progress"}` | 200 |
| DELETE | `/tasks/{id}` | Delete a Todo task (project owner) | 204 |
| GET | `/dashboard/stats` | Dashboard statistics for the caller | 200 |
| GET | `/projects/{id}/activity` | Activity timeline, newest first (members) | 200 |
| GET | `/projects/{id}/audit-log` | Audit log incl. denied actions, IP, request ID; filters `event_type`, `outcome` (owner) | 200 |
| GET | `/audit/me` | The caller's own security events (sign-ins, failures, refreshes, denials) | 200 |

**Task list query parameters** (`GET /tasks` and `GET /projects/{id}/tasks`):

| Parameter | Values |
| --- | --- |
| `search` | Case-insensitive match on title or description |
| `status` | `Todo`, `In Progress`, `Completed` |
| `priority` | `Low`, `Medium`, `High` |
| `project_id` | UUID (only on `/tasks`) |
| `assignee` | `me` or a user UUID |
| `due_from` / `due_to` | `YYYY-MM-DD`, inclusive range on the due date (`due_to` before `due_from` is a 422) |
| `has_due_date` | `true` (scheduled) or `false` (unscheduled) |
| `sort_by` / `order` | `created_at` (default), `updated_at`, `due_date`, `title` / `desc` (default), `asc` |
| `page` / `limit` | ≥ 1 (default 1) / 1–100 (default 10) |

A paginated response looks like this:

```json
{
  "success": true,
  "message": "OK",
  "data": { "items": [ ... ], "page": 1, "limit": 10, "total": 23, "total_pages": 3 }
}
```

**Status codes used:** 200, 201, 204, 400 (business rule, e.g. removing the owner), 401, 403, 404, 409 (duplicate email or member), 422 (validation or completion requirements) and 500 (unexpected error; details are logged, not leaked).

## 10. Testing

**Backend.** You need a running PostgreSQL and `TEST_DATABASE_URL` pointing at an **empty, separate** database. Test dependencies are already in `requirements.txt`.

```bash
cd backend && source .venv/bin/activate
ruff check . && ruff format --check .   # lint
pytest                                  # 210 tests
pytest app/tests/unit                   # PBAC unit tests only (no database needed)
```

- **Unit tests** (`tests/unit/`):
  - `test_policies.py` covers every policy and condition on in-memory snapshots, `AllOf`/`AnyOf` semantics, default deny, and the 403 versus 422 deny kinds.
  - `test_policy_loader.py` covers the YAML policy file and every validation rule of the loader.
- **API tests** (`tests/api/`) make real HTTP requests against PostgreSQL. The schema is built by running the Alembic migrations, and each test runs in a rolled-back transaction. They cover:
  - authentication and token edge cases
  - project, member and task CRUD
  - validation and status codes
  - search, filters, sorting and pagination
  - dashboard scoping
  - refresh-token rotation, reuse detection, revocation and expiry (`test_refresh_tokens.py`)
  - the activity timeline and audit log: event content, ordering, visibility per role, denial auditing (`test_activity.py`)
  - all seven policies with allowed and denied callers (owner, member, assignee, outsider)

**Frontend.**

```bash
cd frontend && npm run lint && npm run build
```

**Browser end-to-end workflow.** `e2e/workflow.mjs` drives the real UI in headless Google Chrome through the assignment's User A / User B scenario: registration, membership, task creation and assignment, blocked then successful completion, prohibited actions for both users, the activity timeline and owner-only audit log, account activity, silent token refresh, the mobile layout, and session expiry. It also regenerates the screenshots.

```bash
docker compose up --build -d
cd e2e && npm ci && npm test                     # BASE_URL defaults to http://localhost:3000
```

Latest results and a per-file breakdown are in [`docs/testing.md`](docs/testing.md).

## 11. Assumptions and trade-offs

**Membership and ownership**
- **The project owner is automatically a member.** Creating a project inserts the owner's membership row in the same transaction. Every "member" rule then applies uniformly, and the owner shows up in member lists and assignee choices.
- **Only the owner adds or removes members** (`project:manage_members`). Members can be added by email (with a search box in the UI) or by user ID. Only registered users can be added; there are no email invitations.
- **The owner can't be removed** from their own project (400). Ownership transfer is out of scope.
- **Removing a member unassigns their open tasks.** Their `Todo` and `In Progress` tasks get `assignee_id = NULL`, so they reappear as unassigned work. `Completed` tasks keep the assignee as history. Tasks they *created* stay in the project.

**Tasks**
- **Assignees must be members** of the task's project (422 otherwise), both on create and on reassignment.
- **Required information for completion** is title, description, priority and due date, plus an assignee. Title and priority are always present by schema. In practice, completion requires a non-blank description, a due date and an assignee. The list lives in one constant: `REQUIRED_TASK_FIELDS_FOR_COMPLETION`.
- **Task update is strict about the spec.** Only the task's creator or assignee may update it, and they must still be project members. The project owner gets no override. Deletion is separately allowed for the owner while the task is `Todo`, as the spec requires.
- **Status changes go through `task:update`.** Anyone who may update a task may move it between statuses, and moving to `Completed` additionally requires `task:complete`. There are no restricted transitions; for example, `Completed → Todo` is allowed for reopening.
- **Due dates can't be set in the past** when creating a task or changing its due date. Existing overdue tasks can still be edited without touching the date. The UI marks overdue tasks.
- **Deleting a project deletes its tasks and memberships** (database `ON DELETE CASCADE`, behind an explicit confirmation in the UI). This is intentional: tasks have no meaning outside their project.

**Dashboard definitions** (computed only over projects the user is a member of)
- *Total Projects*: projects the user is a member of.
- *Active Projects*: projects with at least one task that isn't `Completed`.
- *Total / Completed Tasks*: all tasks in those projects, and those with status `Completed`.
- *Pending Tasks*: `Todo + In Progress`, i.e. total minus completed.

**Authentication**
- **Logout** stores the token's `jti` in `revoked_tokens`, so a logged-out token is rejected immediately even though JWTs are stateless. Other sessions of the same user stay valid. The trade-off is one indexed primary-key lookup per request, and expired rows are pruned on logout.
- **Access tokens live 15 minutes; refresh tokens 7 days, sliding.** Refresh tokens are opaque random strings, stored only as SHA-256 hashes, and rotated on every use. All tokens of a login share a session (`family_id`, embedded in the access token as `sid`). Reusing a rotated token revokes the whole session, except within a 10-second grace window that covers two tabs refreshing at once. Logout, or a failed refresh, sends the user to login with a message.
- **Tokens are stored in `localStorage`.** This is simple and works with the same-origin proxy, but it is readable by injected scripts if an XSS bug existed. Mitigations: React escapes output by default, there is no `dangerouslySetInnerHTML`, access tokens are short-lived, sessions are server-side revocable, refresh tokens rotate with reuse detection, and tokens are cleared when a refresh fails. A production hardening step would be an HttpOnly, Secure, SameSite cookie with CSRF protection.
- **User search** lets any signed-in user look up other registered users by name or email (minimum 3 characters, at most 10 results). It's needed to add members, and it exposes only names and emails. A multi-tenant deployment would scope this to an organization.

**Activity and audit**
- **One `activity_events` table** serves both views. Events are written in the same transaction as the change they describe, so a rolled-back change leaves no event. Denied actions are the exception: they are committed immediately, because the request is about to fail.
- **Visibility.** Members see the timeline (business events only). Only the project owner sees the audit log, which adds denied attempts, outcomes, IP addresses and request IDs. Everyone sees their own security history at `/audit/me`.
- **Retention.** Events survive deleting a project or user (`SET NULL` foreign keys). Project-level history is no longer reachable through the API once the project is gone; `project.deleted` stays in the owner's security history. There is no automatic pruning.
- **Client IP** comes from uvicorn's proxy-header handling (`X-Forwarded-For` set by Nginx). The container trusts forwarded headers from any peer, so someone calling the published backend port directly could spoof the recorded IP. Restricting `--forwarded-allow-ips` to the proxy, or not publishing port 8000, closes that in production.

**Engineering**
- **Sync SQLAlchemy** rather than async: simpler code and tests, and FastAPI runs sync endpoints in a thread pool. This is ample for this workload.
- **UUID primary keys** avoid enumerable IDs in URLs.
- **Policies are pure functions over snapshots.** Membership is loaded once per request by `resource_loader`. The cost is one small query, and the benefit is policies that are trivially testable and free of hidden database access.
- **Drag and drop uses `@dnd-kit/core`** (pointer, touch and keyboard sensors). Cards only move between columns, so `@dnd-kit/sortable` is not needed. The task page keeps a status dropdown as the non-drag alternative, and the completion policy stays server-enforced: the board pre-checks missing fields to avoid a pointless request, and rolls back on any server refusal.
- **Per-task permissions in lists** come from the same PBAC engine as the detail endpoint. Project membership for the whole page is loaded with one query, so the list costs no extra queries per task (covered by a query-count test).
- **Demo data loads on startup.** `docker compose up` sets `SEED_DEMO=true`, so the backend seeds the demo account (`aryan@gmail.com` / `aryan@123`), three teammates (`priya.sharma@example.com`, `rohan.mehta@example.com`, `neha.kapoor@example.com`, password `Teammate123`), 7 projects and 93 tasks. The seed skips anything that already exists, so restarts never duplicate data. `SEED_DEMO=false docker compose up` starts with an empty database, and the same script runs manually with `python3 backend/scripts/seed_demo.py`.

## 12. Repository structure

```text
arth-project-management-platform/
├── backend/
│   ├── app/
│   │   ├── authorization/   # PBAC: actions, resources, conditions, policies, engine, scopes
│   │   ├── core/            # config, logging, exceptions, security
│   │   ├── database/        # base, engine/session
│   │   ├── dependencies/    # auth + query-parameter dependencies
│   │   ├── models/          # SQLAlchemy models and enums
│   │   ├── routers/         # FastAPI routers
│   │   ├── schemas/         # Pydantic schemas and response envelope
│   │   ├── services/        # business logic
│   │   ├── tests/           # unit/ and api/
│   │   └── main.py
│   ├── alembic/             # migrations
│   ├── scripts/seed_demo.py # optional demo data through the public API
│   ├── Dockerfile, entrypoint.sh, requirements.txt, pyproject.toml, .env.example
├── frontend/
│   ├── src/                 # components/, context/, hooks/, layouts/, pages/, services/, utils/
│   ├── Dockerfile, nginx.conf, package.json, vite.config.js, .env.example
├── e2e/                     # browser workflow (playwright-core)
├── docs/                    # architecture.md, testing.md, requirements-checklist.md,
│                            # openapi.json, postman/, screenshots/
├── docker-compose.yml
├── .env.example
└── README.md
```

## 13. Screenshots

| | |
| --- | --- |
| ![Dashboard](docs/screenshots/07-dashboard.png) Dashboard | ![Project details](docs/screenshots/04-project-details-owner.png) Project details (owner) |
| ![Completion blocked](docs/screenshots/05-task-completion-blocked.png) Completion blocked with missing fields | ![Task completed](docs/screenshots/06-task-completed.png) Task completed |
| ![My tasks](docs/screenshots/08-my-tasks.png) My tasks with search and filters | ![Swagger](docs/screenshots/10-swagger-docs.png) Swagger UI |
| ![Register validation](docs/screenshots/01-register-validation.png) Registration validation | ![Mobile dashboard](docs/screenshots/09-mobile-dashboard.png) Mobile layout |
| ![Audit log](docs/screenshots/12-audit-log-denied.png) Owner audit log with a denied action | ![Account activity](docs/screenshots/13-account-activity.png) Account activity |
| ![Board](docs/screenshots/14-board.png) Board with drag and drop and locked cards | ![Cards](docs/screenshots/15-cards-view.png) Cards view |
| ![Calendar](docs/screenshots/16-calendar-view.png) Calendar with an unscheduled panel | ![Board in dark mode](docs/screenshots/18-board-dark.png) Dark mode |
