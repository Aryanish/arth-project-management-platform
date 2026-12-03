# Architecture

This document goes deeper than the README into how the pieces fit together and why.

## System overview

```mermaid
flowchart LR
    Browser["Browser (React SPA)"] -->|"HTTP :3000"| Nginx["frontend container<br/>Nginx: static build + /api proxy"]
    Nginx -->|"/api/*, /docs"| Api["backend container<br/>FastAPI + Uvicorn :8000"]
    Api -->|"SQLAlchemy / psycopg 3"| Db[("db container<br/>PostgreSQL 16<br/>volume: pgdata")]
```

- In Docker, the browser only talks to Nginx. Nginx serves the compiled React app and reverse-proxies `/api`, `/docs`, `/redoc` and `/openapi.json` to the backend. The SPA and the API therefore share one origin and CORS is not involved.
- In local development, the Vite dev server plays the same role: it proxies `/api` to `localhost:8000`.
- On every start, the backend container runs `alembic upgrade head` before Uvicorn starts, so a fresh database is always migrated.

## Backend layers

```mermaid
flowchart TB
    Router["routers/*<br/>HTTP shape, status codes, dependencies"] --> Service["services/*<br/>business rules, transactions"]
    Service --> Loader["authorization/resource_loader<br/>builds immutable resource snapshots"]
    Service --> Engine["authorization/policy_engine<br/>authorize / enforce"]
    Engine --> Policies["policies.yaml (via policy_loader)<br/>rule trees"]
    Policies --> Conditions["conditions<br/>named, pure predicates"]
    Service --> Models["models/* (SQLAlchemy)"]
    Models --> Database[("PostgreSQL")]
```

| Package | Responsibility |
| --- | --- |
| `app/core` | Settings from the environment, logging and request-ID middleware, the exception hierarchy and handlers, password hashing and JWT helpers |
| `app/database` | Declarative base with a naming convention, timestamp mixin, engine and session factory |
| `app/models` | SQLAlchemy models and enums |
| `app/schemas` | Pydantic request and response models, plus the `{success, message, data}` envelope |
| `app/dependencies` | `get_current_user` (JWT, `jti` and session revocation check) and query-parameter parsing for task filters |
| `app/authorization` | The PBAC layer (see below) |
| `app/services` | Use cases: auth, projects and members, tasks, dashboard |
| `app/routers` | Thin FastAPI routers that translate HTTP to service calls |

Rules that keep the layers honest:

- Routers never touch the ORM and never make authorization decisions. They validate input through schemas and call a service.
- Services never compare owner IDs or membership directly. They build a resource snapshot and call `enforce(user, action, resource)`.
- Policies never touch the database. They are pure functions of `(subject, resource)`, which is why they can be unit-tested without Postgres.

## Request lifecycle

The example below is `PATCH /api/tasks/{id}` with `{"status": "Completed"}`:

1. `RequestLoggingMiddleware` assigns a request ID, and later logs the method, path, status and duration.
2. `get_current_user` decodes the bearer token, checks its signature, expiry, type and `jti` against `revoked_tokens` and its session (`sid`) against `refresh_tokens`, and loads the user. Any failure returns 401.
3. The `TaskPatch` schema validates the body. Unknown enum values or wrong types return 422 with per-field errors.
4. `task_service.update_task`:
   1. Loads the task (404 if it doesn't exist) and builds a `TaskResource` snapshot, including the project's member IDs.
   2. Calls `enforce(user, TASK_UPDATE, current)`. A user who is neither the creator nor the assignee gets 403.
   3. Validates input that depends on the database: the assignee must be a project member, and a new due date can't be in the past.
   4. Builds `proposed = current.with_changes(**changes)`. If the proposed status is Completed, it calls `enforce(user, TASK_COMPLETE, proposed)`. Missing assignee or fields return 422 with `missing_fields`.
   5. Applies the changes, commits and returns a `TaskDetail` that includes the caller's permissions.
5. On error, a centralized exception handler converts any `AppError` into `{success: false, message, errors}` with the right status code.

## PBAC design

### Vocabulary

- **Subject**: the authenticated user (only `id` is used).
- **Action**: a value of the `Action` enum, such as `project:update` or `task:complete`.
- **Resource**: an immutable snapshot, either `ProjectResource(id, owner_id, member_ids)` or `TaskResource(id, project, created_by, assignee_id, status, priority, title, description, due_date)`.
- **Condition**: a named predicate with a failure message, for example `is_project_owner`. Some conditions also report details, such as `missing_fields`.
- **Rule**: a `Check(condition)`, `AllOf(rules...)` or `AnyOf(rules...)`.
- **Policy**: `{action, resource_type, rule, description, deny_message, deny_kind}`.
- **Decision**: `{allowed, action, reason, deny_kind, failures}`.

### Decision algorithm

```text
authorize(subject, action, resource):
    policy = registry[action]                 # no policy → deny (default deny)
    assert policy.resource_type == resource.resource_type
    failures = policy.rule.evaluate(subject, resource)
        Check  → [] if condition passes, else [failure]
        AllOf  → concatenation of every child's failures
        AnyOf  → [] as soon as one child passes, else all child failures
    return Decision(allowed = failures == [], ...)

enforce(...):
    deny + deny_kind FORBIDDEN  → AuthorizationError  → 403
    deny + deny_kind VALIDATION → PolicyValidationError → 422 (with failures)
```

Two deny kinds exist because the spec mixes *permission* rules (who may act) with *state* rules (task completion depends on the task's data, not on who you are). A completion attempt on an incomplete task is a client-correctable problem, so it is reported as 422 with the exact missing fields. Permission failures stay 403, and only the condition name and message are exposed.

### Policy table

The policies are declared in `app/authorization/policies.yaml`. At import time, `policy_loader` validates the file against the `Action` enum and the condition registry and builds the `Check`/`AllOf`/`AnyOf` trees. An invalid file raises `PolicyConfigError` and the application doesn't start. `PBAC_POLICY_FILE` selects an alternate file.

| Action | Rule | Deny |
| --- | --- | --- |
| `project:view` | `is_project_member` | 403 |
| `project:update` | `is_project_owner` | 403 |
| `project:delete` | `is_project_owner` | 403 |
| `project:manage_members` | `is_project_owner` | 403 |
| `project:view_audit` | `is_project_owner` | 403 |
| `task:create` | `is_project_member` | 403 |
| `task:view` | `is_project_member` | 403 |
| `task:update` | `is_project_member AND (is_task_creator OR is_task_assignee)` | 403 |
| `task:delete` | `task_status_is_todo AND is_project_owner` | 403 |
| `task:complete` | `task_has_assignee AND task_required_fields_complete` | 422 |

### Lists versus single resources

You can't check a policy row by row for a list endpoint. Instead, `authorization/scopes.py` exposes `visible_project_ids(user_id)`, a subquery that encodes exactly the same rule as `project:view` (membership). Every list query (projects, tasks, dashboard stats) filters through it, so a user can never see data from a project they don't belong to.

### Permissions in responses

`GET /projects/{id}` and `GET /tasks/{id}` return a `permissions` object, for example `can_update`, `can_delete`, `can_manage_members`, `can_complete`. It is computed by calling `authorize` for each action against the same snapshot. The frontend uses it to hide or disable controls. It never re-implements the rules, so the UI and API can't drift apart. The API still enforces every request.

Task **list** responses (`GET /tasks`, `GET /projects/{id}/tasks`) include the same `permissions` object per task, so the board can lock cards the caller cannot edit. Project membership for the whole page is fetched with one query (`project_member_ids_by_project`) and each flag still comes from `authorize`, so list cost does not grow per task.

## Database

```mermaid
erDiagram
    users ||--o{ projects : "owns (owner_id, RESTRICT)"
    users ||--o{ project_members : "is member (CASCADE)"
    projects ||--o{ project_members : "has (CASCADE)"
    projects ||--o{ tasks : "contains (CASCADE)"
    users ||--o{ tasks : "created_by (RESTRICT)"
    users ||--o{ tasks : "assignee_id (SET NULL)"
    users ||--o{ refresh_tokens : "has sessions (CASCADE)"
    users ||--o{ activity_events : "actor_id (SET NULL)"
    projects ||--o{ activity_events : "project_id (SET NULL)"

    users {
        uuid id PK
        varchar name
        varchar email UK
        varchar password_hash
        timestamptz created_at
        timestamptz updated_at
    }
    projects {
        uuid id PK
        varchar name
        text description
        uuid owner_id FK
        timestamptz created_at
        timestamptz updated_at
    }
    project_members {
        uuid id PK
        uuid project_id FK
        uuid user_id FK
        timestamptz joined_at
    }
    tasks {
        uuid id PK
        uuid project_id FK
        varchar title
        text description
        uuid created_by FK
        uuid assignee_id FK
        task_priority priority
        task_status status
        timestamptz due_date
        timestamptz created_at
        timestamptz updated_at
    }
    revoked_tokens {
        varchar jti PK
        timestamptz expires_at
        timestamptz revoked_at
    }
    refresh_tokens {
        uuid id PK
        uuid user_id FK
        uuid family_id
        varchar token_hash UK
        timestamptz expires_at
        timestamptz rotated_at
        timestamptz revoked_at
    }
    activity_events {
        uuid id PK
        timestamptz created_at
        varchar category
        varchar event_type
        varchar outcome
        uuid actor_id FK
        uuid project_id FK
        varchar target_type
        uuid target_id
        jsonb details
        varchar request_id
        varchar ip_address
    }
```

- **Normalization**: membership is its own join table with `UNIQUE(project_id, user_id)`. Ownership is a direct foreign key, and the owner also has a membership row so that "member" checks are uniform.
- **Integrity**: PostgreSQL enums `task_status` and `task_priority` constrain values at the database level. Foreign-key `ON DELETE` rules encode the lifecycle: deleting a project cascades to its members and tasks; deleting a user is blocked while they own projects or created tasks; an assignee's deletion unassigns their tasks.
- **Indexes**: every foreign key, `users.email` (unique), `tasks.status` and `tasks.priority`. These are the columns used by filters, joins and the visibility subquery.
- **Migrations**: Alembic manages everything. `0001_initial_schema` was reviewed by hand, so the downgrade also drops the enum types. `0002_activity_events_and_refresh_tokens` adds the two newer tables, and `alembic check` reports no drift between models and migrations.
- **Events**: `activity_events` backs both the project timeline (`category=activity`) and the audit log (`category=audit`). Events are written in the same transaction as the change they describe. `actor_id` and `project_id` use `SET NULL` so history survives deleted users and projects.

## Authentication

- Passwords are hashed with Argon2 (`pwdlib`).
- Access tokens are HS256 JWTs with `sub`, `iat`, `exp`, `jti`, `sid` and `type=access` claims. The lifetime is configurable (default 15 minutes).
- Refresh tokens are opaque random strings (7 days, sliding). Only their SHA-256 hash is stored. `POST /auth/refresh` rotates them: the presented token is marked rotated and a new one is issued in the same session (`family_id`, the access token's `sid`). Presenting an already-rotated token outside a 10-second grace window revokes the whole session and writes an audit event. Expired rows are pruned.
- Logout inserts the token's `jti` into `revoked_tokens` and opportunistically prunes expired rows. Every authenticated request checks this table, so a logged-out token is rejected even before it expires.
- The SPA keeps both tokens in `localStorage` and attaches the access token with an Axios interceptor. On a 401 it refreshes once (shared by all concurrent requests, and aware of a refresh done in another tab) and retries the request. If the refresh fails, it clears the session and redirects to `/login` with an explanatory message.

## Frontend

```text
src/
  services/    Axios instance (envelope unwrapping, ApiError) + one module per resource
  context/     AuthProvider (session restore via /auth/me), ToastProvider, ThemeProvider
  hooks/       useAuth, useToast, useTheme, useAsync (stale-response safe), useDebounce,
               useTaskFilters, useTaskList, useTaskBoard (optimistic moves), useViewPreference
  components/  ui/ primitives (Button, Modal, FormField, Badges, Pagination…) and feature
               components (TaskTable, TaskFilters, MembersPanel, TaskFormModal…)
  components/tasks/  ProjectTasksPanel, ViewSwitcher, TaskBoard, TaskCalendar, TaskListView, TaskCard, QuickAddTask
  layouts/     AppLayout (sidebar + mobile drawer), AuthLayout
  pages/       Login, Register, Dashboard, Projects, ProjectDetails, TaskDetails, MyTasks, 404
```

- Routing uses React Router 7 with `ProtectedRoute` and `PublicOnlyRoute` guards.
- Server state lives in pages via `useAsync`. Task lists share `useTaskList`, which keeps search (debounced), filters and pagination in one place. The API also supports `sort_by` and `order`; the UI uses the default ordering (newest first).
- **Task views.** `ProjectTasksPanel` owns the filters and the Board / List / Cards / Calendar switch (stored in `?view=` and `localStorage`). The board and calendar use `@dnd-kit/core`; moves are optimistic and rolled back with a toast if the server refuses. Completion is still decided by the server (422/403); the UI only pre-checks missing fields to avoid a pointless, audited denial.
- **Theme.** Light, dark or system, stored in `localStorage` (`arth_theme`) and applied as a `dark` class on `<html>` by an inline script before first paint. Tailwind colour variables are remapped under `.dark`, and a `surface` token replaces hard-coded white, so most components needed no dark-specific classes.
- Forms validate on the client for fast feedback, then display the server's per-field errors, which come from the same envelope.
