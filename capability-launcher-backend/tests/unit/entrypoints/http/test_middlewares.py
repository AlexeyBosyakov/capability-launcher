import json
from unittest.mock import AsyncMock, MagicMock, Mock, patch

from fastapi import status

from app.entrypoints.http.middlewares import catch_unhandled_exceptions


class TestCatchUnhandledExceptions:
    async def test_success(self) -> None:
        call_next = AsyncMock()
        request = Mock()

        response = await catch_unhandled_exceptions(request, call_next)

        assert response is call_next.return_value
        call_next.assert_awaited_once_with(request)

    @patch("app.entrypoints.http.middlewares.logger")
    async def test_exception(self, logger_mock: MagicMock) -> None:
        call_next = AsyncMock(side_effect=RuntimeError("boom"))

        response = await catch_unhandled_exceptions(Mock(), call_next)

        assert response.status_code == status.HTTP_500_INTERNAL_SERVER_ERROR
        assert json.loads(bytes(response.body)) == {"detail": "Internal server error", "code": "internal_error"}
        logger_mock.exception.assert_called_once()
