# Test Summary

There are three layers of tests: pure unit tests for the PBAC engine, API tests that run real HTTP requests against PostgreSQL, and a browser walkthrough of the full User A / User B workflow.

## Latest results

| Suite | Command | Result |
| --- | --- | --- |
| Backend lint | `ruff check . && ruff format --check .` | All checks passed |
| Backend unit + API tests | `pytest` | **210 passed** |
| Frontend lint | `npm run lint` | No problems |
| Frontend production build | `npm run build` | Built successfully |
| Browser workflow (against `docker compose`) | `cd e2e && npm test` | E2E workflow passed |
| Docker | `docker compose up --build`, then `down` / `up` | All services healthy, data persisted |

## Backend tests (`backend/app/tests`)

| File | Tests | What it covers |
| --- | --- | --- |
| `unit/test_policies.py` | 36 | Every policy and condition evaluated in isolation on resource snapshots. Covers `AllOf`/`AnyOf` semantics, default deny for unknown actions, resource-type mismatch, 403 versus 422 deny kinds, and `missing_fields` reporting. These run against the engine loaded from `policies.yaml` |
| `unit/test_policy_loader.py` | 19 | The shipped YAML file (every action defined once, expected rule trees and deny kinds), changing a policy without code, and rejection of each invalid configuration (unknown action or condition, task-only condition on a project policy, missing actions, malformed `all`/`any`, bad `deny_kind`/`resource`, unknown or missing keys, duplicate keys, invalid YAML, missing file) with the exact location reported |
| `api/test_auth.py` | 24 | Health check, registration validation (email, password strength, duplicates → 409), login success and failure, `/auth/me`, missing, forged, malformed, expired, wrong-type and revoked tokens, logout revoking only the current session |
| `api/test_projects.py` | 19 | Project CRUD, owner auto-membership, member add/remove rules (unknown user 404, duplicate 409, removing the owner 400), open tasks unassigned on removal while completed history is kept, cascade on delete, user search |
| `api/test_tasks.py` | 36 | Task CRUD, PUT versus PATCH semantics, null rejection, assignee must be a member, completion rules (including supplying missing fields in the same request, and completed tasks keeping their required data), search (case-insensitive, wildcards treated literally), status, priority, project, combined and `assignee=me` filters, sorting, pagination metadata and non-overlapping pages, cross-project isolation, dashboard statistics scoped to membership |
| `api/test_pbac_api.py` | 27 | All seven mandatory policies through HTTP, with allowed and denied callers (owner, member, assignee, outsider), plus the error envelope for denials |
| `api/test_task_list_views.py` | 12 | Per-task `permissions` in list responses for owner, assignee, creator and outsider, `can_complete`, parity with the detail endpoint, no extra queries per task (SQLAlchemy cursor hook), `due_from`/`due_to` inclusivity, `has_due_date`, and invalid ranges → 422 |
| `api/test_refresh_tokens.py` | 15 | Login returns a refresh token, rotation, reuse detection revoking the whole session, the 10-second grace window, revoked and expired tokens, logout revoking the session, access tokens of a revoked session being rejected, audit rows written for each outcome |
| `api/test_activity.py` | 22 | Timeline events for project, member and task changes (content, order, no-op updates recording nothing), unassignment on member removal, audit log visible to the owner only, denied actions recorded with their reason, `/audit/me` scoping, filters and pagination, events surviving project deletion |

### How the API tests isolate data

- The tests use a separate database (`TEST_DATABASE_URL`). The fixture refuses to run if it points at the same database as `DATABASE_URL`.
- The schema is built once per session via `alembic downgrade base` + `alembic upgrade head`, so the migrations themselves are exercised on every run.
- Each test runs inside an outer transaction with SAVEPOINTs, which is rolled back afterwards, so tests are independent and fast.

## Browser workflow (`e2e/workflow.mjs`)

This script drives the real UI in headless Chrome through the assignment's end-to-end scenario. It fails on any uncaught page error or console error.

1. Client-side validation on registration. Register User A and User B. An invalid login shows an error.
2. User A logs in, sees the empty dashboard, creates a project, adds User B as a member and creates a task.
3. User B logs in and sees the shared project, without the owner-only Delete and member-management controls. User B creates a task assigned to themselves.
4. Board view: drag a task between columns, a drag to Completed with missing fields is refused with a toast, and cards the user cannot edit are locked. Cards and Calendar views: reschedule a task by dragging it onto today, and a drop on a past day is refused. Then the List view: search, filters and the empty-search state.
5. User B tries to complete a task with missing information. The 422 lists the missing fields. User B fills them in and completes the task.
6. User B cannot edit a task they neither created nor are assigned to.
7. User A returns and sees the dashboard statistics. Delete is disabled on the Completed task, and the Todo task can be deleted.
8. Mobile layout at 390px: no horizontal overflow on the dashboard, projects, my-tasks or project (board) pages, and the navigation drawer works. Theme: dark mode applies, persists across a reload, and *System* follows the emulated OS preference.
9. The project timeline lists what happened, the owner opens the audit log (IP and request ID), a member has no Audit log tab, and the owner's audit log shows the member's denied completion attempt. The Account activity page lists sign-ins and the failed attempt.
10. An expired access token is renewed silently from the refresh token and the user stays signed in. With no valid refresh token the user is redirected to login.
11. The Swagger UI loads.

The screenshots in [`docs/screenshots`](screenshots) are produced by this run.
