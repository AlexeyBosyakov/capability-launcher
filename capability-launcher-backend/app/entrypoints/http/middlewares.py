from collections.abc import Awaitable, Callable

import structlog
from fastapi import Request, status
from starlette.responses import JSONResponse, Response

logger = structlog.get_logger(__name__)


async def catch_unhandled_exceptions(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
    try:
        return await call_next(request)
    except Exception as e:
        logger.exception(f"Unhandled exception: {e}")
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"detail": "Internal server error", "code": "internal_error"},
        )
