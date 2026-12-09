from uuid import UUID

from app.domain.exceptions import InternalError, NotFoundError


class RunNotFoundError(NotFoundError):
    code = "run_not_found"

    def __init__(self, run_id: UUID) -> None:
        super().__init__(f"Run '{run_id}' not found")
        self.run_id = run_id


class ArtifactNotFoundError(NotFoundError):
    code = "file_not_found"

    def __init__(self, name: str) -> None:
        super().__init__(f"File '{name}' not found")
        self.name = name


class InvalidRunTransitionError(InternalError):
    code = "invalid_run_transition"

    def __init__(self, run_id: UUID, current: str, target: str) -> None:
        super().__init__(f"Run '{run_id}' cannot go from '{current}' to '{target}'")
        self.run_id = run_id
        self.current = current
        self.target = target
