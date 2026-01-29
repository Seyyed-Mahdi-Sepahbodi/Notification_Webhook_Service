from __future__ import annotations

import logging
import sys
import uuid
from typing import Callable

import structlog
from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import Response

from app.core.config import settings


def setup_logging() -> None:
    """
    Configure stdlib logging + structlog.

    - LOG_JSON=true  -> JSON logs (better for production)
    - LOG_JSON=false -> console-friendly logs
    """
    log_level = getattr(logging, settings.log_level.upper(), logging.INFO)

    # 1) standard logging config
    logging.basicConfig(
        level=log_level,
        format="%(message)s",
        stream=sys.stdout,
    )

    # Reduce noisy loggers if needed
    logging.getLogger("uvicorn.error").setLevel(log_level)
    logging.getLogger("uvicorn.access").setLevel(log_level)

    # 2) structlog config
    timestamper = structlog.processors.TimeStamper(fmt="iso", utc=True)

    processors = [
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        timestamper,
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
    ]

    if settings.log_json:
        processors.append(structlog.processors.JSONRenderer())
    else:
        processors.append(structlog.dev.ConsoleRenderer())

    structlog.configure(
        processors=processors,
        wrapper_class=structlog.make_filtering_bound_logger(log_level),
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )


class RequestContextMiddleware(BaseHTTPMiddleware):
    """
    Adds a request_id to each request and logs request/response summary.

    - If client sends X-Request-ID, we keep it; otherwise generate one.
    - Adds X-Request-ID to the response.
    """

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())

        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(
            request_id=request_id,
            method=request.method,
            path=request.url.path,
        )

        log = structlog.get_logger("http")

        try:
            response = await call_next(request)
            log.info("request_completed", status_code=response.status_code)
        except Exception:
            log.exception("request_failed")
            raise
        finally:
            # Always add header
            # (If exception occurred, FastAPI may handle it; still fine.)
            pass

        response.headers["X-Request-ID"] = request_id
        return response
