# ARTH Project Management Platform: quick start

A FastAPI + React + PostgreSQL project management app. Everything runs in Docker, so the only thing you need installed is **Docker Desktop** (or Docker Engine with the Compose plugin).

## Run it

```bash
cd arth-project-management-platform
docker compose up --build
```

The first build takes a few minutes. When the logs show `Application startup complete`, open:

| What | URL |
| --- | --- |
| The app | http://localhost:3000 |
| API docs (Swagger) | http://localhost:8000/docs |

Stop it with `Ctrl+C`, or `docker compose down` if you started it with `-d`.

## Sign in

Demo data (7 projects, 93 tasks) is loaded automatically on the first start.

| Account | Email | Password | Role |
| --- | --- | --- | --- |
| Project owner | `aryan@gmail.com` | `aryan@123` | Owns all 7 projects |
| Teammate | `priya.sharma@example.com` | `Teammate123` | Member of 5 projects |
| Teammate | `rohan.mehta@example.com` | `Teammate123` | Member of 5 projects |
| Teammate | `neha.kapoor@example.com` | `Teammate123` | Member of 6 projects |

Sign in as the owner to see everything. Sign in as a teammate (in another browser or a private window) to see how permissions differ: teammates can only move tasks they created or are assigned to, and cannot delete projects or manage members.

You can also register a brand-new account on the sign-up page.

## Things to try

- **Board view**: drag tasks between Todo, In Progress and Completed. A task can only be completed once it has an assignee, a description, a priority and a due date.
- **List, Cards and Calendar views**: switch with the tabs above the tasks. In the Calendar, drag a task to another day to reschedule it.
- **Light / dark mode**: the toggle is in the top bar.
- **Activity and audit log**: open a project to see its timeline. Owners also get an Audit log tab that includes denied actions.

## Common questions

**Port 3000 or 8000 is already in use.** Run it on other ports:

```bash
FRONTEND_HOST_PORT=3100 BACKEND_HOST_PORT=8100 docker compose up --build
```

then open http://localhost:3100.

**Start with an empty database (no demo data).**

```bash
SEED_DEMO=false docker compose up --build
```

**Reset everything back to a fresh state.**

```bash
docker compose down -v      # -v also deletes the database volume
docker compose up --build
```

**Change secrets or settings.** Copy `.env.example` to `.env` and edit it. Without a `.env` file the app runs with local-only defaults, which is fine for trying it out but not for a real deployment.

## More documentation

- `README.md`: full feature list, architecture, API reference and design decisions.
- `docs/openapi.json` and `docs/postman/`: OpenAPI spec and a Postman collection.
- `docs/testing.md`: how the backend tests and the browser end-to-end test work.
- `docs/architecture.md`: backend and frontend structure and the permission (PBAC) engine.
