import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.authorization import policy_engine
from app.core.config import settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import RequestLoggingMiddleware, configure_logging
from app.routers import api_router

logger = logging.getLogger("app")


def create_app() -> FastAPI:
    configure_logging()

    app = FastAPI(
        title=settings.APP_NAME,
        description=(
            "Jira/Trello-inspired project management API with JWT authentication "
            "and centralized Policy-Based Access Control (PBAC)."
        ),
        version="1.0.0",
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
    )

    app.add_middleware(RequestLoggingMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ALLOWED_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(app)
    app.include_router(api_router)

    logger.info(
        "Application started in %s mode with %d PBAC policies",
        settings.ENVIRONMENT,
        len(policy_engine.policies),
    )
    return app


app = create_app()
