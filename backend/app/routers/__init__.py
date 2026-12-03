from fastapi import APIRouter

from app.routers import activity, auth, dashboard, health, projects, tasks, users

api_router = APIRouter(prefix="/api")
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(projects.router)
api_router.include_router(projects.members_router)
api_router.include_router(tasks.router)
api_router.include_router(activity.router)
api_router.include_router(dashboard.router)
