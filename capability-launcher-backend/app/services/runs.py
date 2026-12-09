from functools import partial
from pathlib import Path
from typing import Any
from uuid import UUID

from app.domain.capabilities.exceptions import (
    CapabilityNotFoundError,
    EnvironmentBuildFailedError,
    EnvironmentNotReadyError,
    InvalidParamsError,
)
from app.domain.capabilities.models import Capability, EnvStatus
from app.domain.capabilities.ports import (
    CapabilitiesRepository,
    CapabilityLocks,
    CapabilityStorage,
    EnvironmentBuilder,
    SchemaValidator,
)
from app.domain.runs.exceptions import ArtifactNotFoundError, RunNotFoundError
from app.domain.runs.models import INTERRUPTED_ERROR, Run, RunResult
from app.domain.runs.ports import ProcessRunner, RunArtifacts, RunScheduler, RunsRepository


class RunsService:
    def __init__(
        self,
        runs: RunsRepository,
        capabilities: CapabilitiesRepository,
        storage: CapabilityStorage,
        builder: EnvironmentBuilder,
        locks: CapabilityLocks,
        artifacts: RunArtifacts,
        processes: ProcessRunner,
        scheduler: RunScheduler,
        schema_validator: SchemaValidator,
    ) -> None:
        self._runs = runs
        self._capabilities = capabilities
        self._storage = storage
        self._builder = builder
        self._locks = locks
        self._artifacts = artifacts
        self._processes = processes
        self._scheduler = scheduler
        self._schema_validator = schema_validator

    async def start(self, capability_id: UUID, params: dict[str, Any]) -> Run:
        async with self._locks.lock(capability_id):
            capability = await self._get_capability(capability_id)
            self._check_environment(capability)
            if errors := self._schema_validator.validate(capability.manifest.inputs, params):
                raise InvalidParamsError(errors)
            run = Run.create(capability)
            await self._runs.add(run)
            await self._scheduler.submit(run, partial(self._execute, run.model_copy(deep=True), capability, params))
            return run

    async def get(self, capability_id: UUID, run_id: UUID) -> Run:
        run = await self._runs.get(run_id)
        if run is None or run.capability_id != capability_id:
            raise RunNotFoundError(run_id)
        return run

    async def get_by_capability(self, capability_id: UUID, limit: int) -> list[Run]:
        await self._get_capability(capability_id)
        return await self._runs.get_by_capability(capability_id, limit)

    async def get_output_file(self, capability_id: UUID, run_id: UUID, name: str) -> Path:
        run = await self.get(capability_id, run_id)
        file = await self._artifacts.get_output_file(run.capability_id, run.id, name)
        if file is None:
            raise ArtifactNotFoundError(name)
        return file

    async def fail_interrupted(self) -> None:
        for run in await self._runs.get_running():
            run.fail(INTERRUPTED_ERROR)
            await self._runs.update(run)

    async def _execute(self, run: Run, capability: Capability, params: dict[str, Any]) -> None:
        finished = run.model_copy(deep=True)
        try:
            finished.finish(await self._run(run, capability, params))
            await self._runs.update(finished)
        except Exception as error:
            run.fail(f"internal error: {error}")
            await self._runs.update(run)
            raise

    async def _run(self, run: Run, capability: Capability, params: dict[str, Any]) -> RunResult:
        workspace = await self._artifacts.create_workspace(capability.id, run.id)
        python = self._builder.get_python(capability.id)
        script = self._storage.get_capability_dir(capability) / capability.manifest.entrypoint
        process = await self._processes.run(python, script, workspace, params)
        return await self._artifacts.read_result(workspace, process.exit_code, process.error)

    def _check_environment(self, capability: Capability) -> None:
        if capability.env_status == EnvStatus.BUILDING:
            raise EnvironmentNotReadyError(capability.id)
        if capability.env_status == EnvStatus.FAILED:
            raise EnvironmentBuildFailedError(capability.id)

    async def _get_capability(self, capability_id: UUID) -> Capability:
        capability = await self._capabilities.get(capability_id)
        if capability is None:
            raise CapabilityNotFoundError(capability_id)
        return capability
