from abc import ABC, abstractmethod
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any
from uuid import UUID

from app.domain.runs.models import ProcessExit, Run, RunResult, RunWorkspace


class RunsRepository(ABC):
    @abstractmethod
    async def add(self, run: Run) -> None:
        raise NotImplementedError

    @abstractmethod
    async def update(self, run: Run) -> None:
        raise NotImplementedError

    @abstractmethod
    async def get(self, run_id: UUID) -> Run | None:
        raise NotImplementedError

    @abstractmethod
    async def get_by_capability(self, capability_id: UUID, limit: int) -> list[Run]:
        raise NotImplementedError

    @abstractmethod
    async def get_running(self) -> list[Run]:
        raise NotImplementedError


class RunScheduler(ABC):
    """Runs each run's job in the background, a limited number at a time."""

    @abstractmethod
    async def submit(self, run: Run, job: Callable[[], Awaitable[None]]) -> None:
        """Schedules `job` for `run` and returns without waiting for it."""
        raise NotImplementedError

    @abstractmethod
    async def cancel_capability_runs(self, capability_id: UUID) -> list[UUID]:
        """Cancels the capability's scheduled jobs, waits until they stop and returns their run ids."""
        raise NotImplementedError


class ProcessRunner(ABC):
    """Runs a capability's entrypoint as a separate process."""

    @abstractmethod
    async def run(self, python: Path, script: Path, workspace: RunWorkspace, params: dict[str, Any]) -> ProcessExit:
        raise NotImplementedError


class RunArtifacts(ABC):
    @abstractmethod
    async def create_workspace(self, capability_id: UUID, run_id: UUID) -> RunWorkspace:
        raise NotImplementedError

    @abstractmethod
    async def read_result(self, workspace: RunWorkspace, exit_code: int | None, error: str | None) -> RunResult:
        """The run's captured output, logs and output files, together with how it ended."""
        raise NotImplementedError

    @abstractmethod
    async def get_output_file(self, capability_id: UUID, run_id: UUID, name: str) -> Path | None:
        raise NotImplementedError

    @abstractmethod
    async def delete_capability_runs(self, capability_id: UUID) -> None:
        raise NotImplementedError
