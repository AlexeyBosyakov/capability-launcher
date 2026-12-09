from http import HTTPStatus
from typing import Any

import structlog
from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException
from starlette.responses import JSONResponse

from app.domain.exceptions import (
    ClientError,
    ClientValidationError,
    ConflictError,
    NotFoundError,
    ServerError,
)

logger = structlog.get_logger(__name__)

_CLIENT_ERROR_CODES: dict[type[Exception], int] = {
    ClientValidationError: status.HTTP_422_UNPROCESSABLE_CONTENT,
    ConflictError: status.HTTP_409_CONFLICT,
    NotFoundError: status.HTTP_404_NOT_FOUND,
}


def _get_code_by_error(exc: Exception, codes: dict[type[Exception], int]) -> int | None:
    for error_type in type(exc).__mro__:
        if error_type in codes:
            return codes[error_type]
    return None


def _build_error_response(exc: Exception, status_code: int, detail: str) -> JSONResponse:
    content: dict[str, object] = {"detail": detail}
    if code := getattr(exc, "code", None):
        content["code"] = code
    if isinstance(exc, ClientValidationError) and exc.errors:
        content["errors"] = exc.errors
    return JSONResponse(status_code=status_code, content=content)


async def handle_client_error(_: Request, exc: Exception) -> JSONResponse:
    error_code = _get_code_by_error(exc, _CLIENT_ERROR_CODES)
    if not error_code:
        logger.error("could not identify client error, defaulting to 400", error_type=type(exc).__name__)
        error_code = status.HTTP_400_BAD_REQUEST
    logger.warning(str(exc))

    return _build_error_response(exc, error_code, str(exc))


async def handle_server_error(_: Request, exc: Exception) -> JSONResponse:
    logger.exception(str(exc))
    return _build_error_response(exc, status.HTTP_500_INTERNAL_SERVER_ERROR, "Internal server error")


async def handle_request_validation_error(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, RequestValidationError)
    errors = [_format_validation_error(error) for error in exc.errors()]
    logger.warning("invalid request", errors=errors)
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        content={"detail": "Invalid request", "code": ClientValidationError.code, "errors": errors},
    )


async def handle_http_exception(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, HTTPException)
    code = HTTPStatus(exc.status_code).phrase.lower().replace(" ", "_").replace("-", "_")
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": str(exc.detail), "code": code},
        headers=exc.headers,
    )


def _format_validation_error(error: dict[str, Any]) -> str:
    location = ".".join(str(part) for part in error.get("loc", ()))
    return f"{location}: {error['msg']}" if location else str(error["msg"])


def register_exception_handlers(app: FastAPI) -> None:
    app.add_exception_handler(ClientError, handle_client_error)
    app.add_exception_handler(ServerError, handle_server_error)
    app.add_exception_handler(RequestValidationError, handle_request_validation_error)
    app.add_exception_handler(HTTPException, handle_http_exception)
