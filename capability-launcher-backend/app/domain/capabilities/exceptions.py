from uuid import UUID

from app.domain.exceptions import ClientValidationError, ConflictError, NotFoundError


class CapabilityNotFoundError(NotFoundError):
    code = "capability_not_found"

    def __init__(self, capability_id: UUID) -> None:
        super().__init__(f"Capability '{capability_id}' not found")
        self.capability_id = capability_id


class CapabilityBusyError(ConflictError):
    code = "capability_busy"

    def __init__(self, capability_id: UUID) -> None:
        super().__init__(f"Capability '{capability_id}' has a run in progress; try again later")
        self.capability_id = capability_id


class InvalidBundleError(ClientValidationError):
    code = "invalid_bundle"

    def __init__(self, errors: list[str]) -> None:
        super().__init__("Invalid capability files", errors)


class ManifestSyntaxError(ClientValidationError):
    """The manifest file cannot be parsed; raised by `ManifestParser` implementations."""

    code = "invalid_manifest"


class InvalidParamsError(ClientValidationError):
    code = "invalid_params"

    def __init__(self, errors: list[str]) -> None:
        super().__init__("Invalid params", errors)


class EnvironmentNotReadyError(ConflictError):
    code = "environment_not_ready"

    def __init__(self, capability_id: UUID) -> None:
        super().__init__(f"Capability '{capability_id}' environment is still being built; try again later")
        self.capability_id = capability_id


class EnvironmentBuildFailedError(ConflictError):
    code = "environment_build_failed"

    def __init__(self, capability_id: UUID) -> None:
        super().__init__(f"Capability '{capability_id}' environment build failed; republish the capability to retry")
        self.capability_id = capability_id
