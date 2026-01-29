from __future__ import annotations

from fastapi import FastAPI

from app.core.config import settings
from app.core.logging import RequestContextMiddleware, setup_logging
from app.routers.health import router as health_router


def create_app() -> FastAPI:
    setup_logging()

    app = FastAPI(
        title=settings.app_name,
        debug=settings.debug,
        version="0.1.0",
    )

    # Middleware for request_id + request logging
    app.add_middleware(RequestContextMiddleware)

    # Routers
    app.include_router(health_router)

    return app


app = create_app()
