import json
from unittest.mock import MagicMock, Mock, call, patch
from uuid import uuid4

from fastapi import status
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException

from app.domain.capabilities.exceptions import (
    CapabilityBusyError,
    CapabilityNotFoundError,
    InvalidParamsError,
)
from app.domain.exceptions import ClientError, ServerError
from app.domain.runs.exceptions import InvalidRunTransitionError
from app.entrypoints.http.exception_handlers import (
    handle_client_error,
    handle_http_exception,
    handle_request_validation_error,
    handle_server_error,
    register_exception_handlers,
)

LOGGER = "app.entrypoints.http.exception_handlers.logger"


class TestHandleClientError:
    @patch(LOGGER)
    async def test_not_found(self, logger_mock: MagicMock) -> None:
        exc = CapabilityNotFoundError(uuid4())

        response = await handle_client_error(Mock(), exc)

        assert response.status_code == status.HTTP_404_NOT_FOUND
        assert json.loads(bytes(response.body)) == {"detail": str(exc), "code": "capability_not_found"}
        logger_mock.warning.assert_called_once_with(str(exc))

    @patch(LOGGER)
    async def test_conflict(self, logger_mock: MagicMock) -> None:
        response = await handle_client_error(Mock(), CapabilityBusyError(uuid4()))

        assert response.status_code == status.HTTP_409_CONFLICT
        logger_mock.warning.assert_called_once()

    @patch(LOGGER)
    async def test_validation_error(self, logger_mock: MagicMock) -> None:
        exc = InvalidParamsError(["'text' is a required property"])

        response = await handle_client_error(Mock(), exc)

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
        assert json.loads(bytes(response.body)) == {
            "detail": "Invalid params",
            "code": "invalid_params",
            "errors": ["'text' is a required property"],
        }
        logger_mock.warning.assert_called_once()

    @patch(LOGGER)
    async def test_unknown_client_error(self, logger_mock: MagicMock) -> None:
        response = await handle_client_error(Mock(), ClientError("bad request"))

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert json.loads(bytes(response.body)) == {"detail": "bad request", "code": "client_error"}
        logger_mock.error.assert_called_once()


class TestHandleServerError:
    @patch(LOGGER)
    async def test_internal_error(self, logger_mock: MagicMock) -> None:
        exc = InvalidRunTransitionError(uuid4(), "succeeded", "finished")

        response = await handle_server_error(Mock(), exc)

        assert response.status_code == status.HTTP_500_INTERNAL_SERVER_ERROR
        assert json.loads(bytes(response.body)) == {
            "detail": "Internal server error",
            "code": "invalid_run_transition",
        }
        logger_mock.exception.assert_called_once_with(str(exc))

    @patch(LOGGER)
    async def test_base_server_error(self, logger_mock: MagicMock) -> None:
        response = await handle_server_error(Mock(), ServerError("boom"))

        assert response.status_code == status.HTTP_500_INTERNAL_SERVER_ERROR
        assert json.loads(bytes(response.body)) == {"detail": "Internal server error", "code": "server_error"}
        logger_mock.exception.assert_called_once_with("boom")


class TestHandleRequestValidationError:
    @patch(LOGGER)
    async def test_success(self, logger_mock: MagicMock) -> None:
        exc = RequestValidationError(
            [
                {"loc": ("query", "limit"), "msg": "Input should be less than or equal to 200"},
                {"loc": (), "msg": "Field required"},
            ]
        )

        response = await handle_request_validation_error(Mock(), exc)

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
        assert json.loads(bytes(response.body)) == {
            "detail": "Invalid request",
            "code": "validation_error",
            "errors": ["query.limit: Input should be less than or equal to 200", "Field required"],
        }
        logger_mock.warning.assert_called_once()


class TestHandleHttpException:
    async def test_not_found(self) -> None:
        response = await handle_http_exception(Mock(), HTTPException(status.HTTP_404_NOT_FOUND))

        assert response.status_code == status.HTTP_404_NOT_FOUND
        assert json.loads(bytes(response.body)) == {"detail": "Not Found", "code": "not_found"}

    async def test_method_not_allowed(self) -> None:
        exc = HTTPException(status.HTTP_405_METHOD_NOT_ALLOWED, headers={"Allow": "GET"})

        response = await handle_http_exception(Mock(), exc)

        assert response.status_code == status.HTTP_405_METHOD_NOT_ALLOWED
        assert json.loads(bytes(response.body)) == {"detail": "Method Not Allowed", "code": "method_not_allowed"}
        assert response.headers["allow"] == "GET"


class TestRegisterExceptionHandlers:
    def test_success(self) -> None:
        app = Mock()

        register_exception_handlers(app)

        assert app.add_exception_handler.call_args_list == [
            call(ClientError, handle_client_error),
            call(ServerError, handle_server_error),
            call(RequestValidationError, handle_request_validation_error),
            call(HTTPException, handle_http_exception),
        ]
