class BaseError(Exception):
    """Base class for the application exceptions; `code` is a stable, machine-readable identifier."""

    code: str = "error"


class ClientError(BaseError):
    """The request cannot be served as sent; the message is safe to show to the client."""

    code = "client_error"


class ClientValidationError(ClientError):
    code = "validation_error"

    def __init__(self, message: str, errors: list[str] | None = None) -> None:
        super().__init__(message)
        self.errors = errors or []


class NotFoundError(ClientError):
    code = "not_found"


class ConflictError(ClientError):
    code = "conflict"


class ServerError(BaseError):
    """Something failed on our side; the message is logged but not shown to the client."""

    code = "server_error"


class InternalError(ServerError):
    code = "internal_error"
