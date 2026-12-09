from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path
from typing import Self
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field

from app.domain.capabilities.models import Capability
from app.domain.runs.exceptions import InvalidRunTransitionError


class RunStatus(StrEnum):
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"

    @property
    def is_final(self) -> bool:
        return self is not RunStatus.RUNNING


INTERRUPTED_ERROR = "interrupted: API restarted"


class CancelReason(StrEnum):
    CAPABILITY_UPDATED = "capability updated"
    CAPABILITY_DELETED = "capability deleted"


class RunWorkspace(BaseModel):
    """Where a run's process works; the `RunArtifacts` implementation decides the layout and creates it."""

    model_config = ConfigDict(frozen=True)

    root: Path
    stdout: Path
    stderr: Path
    outputs: Path


class ProcessExit(BaseModel):
    """How a run's process ended."""

    model_config = ConfigDict(frozen=True)

    exit_code: int | None
    timed_out_after: int | None = None
    """Seconds after which the process was killed for running too long; `None` when it ended on its own."""

    @property
    def error(self) -> str | None:
        """Why the run failed, or `None` when the process succeeded."""
        if self.timed_out_after is not None:
            return f"timed out after {self.timed_out_after}s"
        if self.exit_code != 0:
            return f"exited with code {self.exit_code}"
        return None


class RunResult(BaseModel):
    exit_code: int | None = None
    output: str = ""
    logs: str = ""
    files: list[str] = Field(default_factory=list)
    error: str | None = None


class Run(BaseModel):
    id: UUID
    capability_id: UUID
    status: RunStatus
    result: RunResult | None = None
    created_at: datetime

    @classmethod
    def create(cls, capability: Capability) -> Self:
        return cls(
            id=uuid4(),
            capability_id=capability.id,
            status=RunStatus.RUNNING,
            created_at=datetime.now(UTC),
        )

    def finish(self, result: RunResult) -> None:
        if self.status.is_final:
            raise InvalidRunTransitionError(self.id, self.status, "finished")
        self.status = RunStatus.SUCCEEDED if result.error is None else RunStatus.FAILED
        self.result = result

    def fail(self, error: str) -> None:
        self.finish(RunResult(error=error))
