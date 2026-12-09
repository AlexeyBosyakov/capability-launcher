from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, Mock, call, patch
from uuid import uuid4

import pytest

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
from app.domain.runs.models import INTERRUPTED_ERROR, ProcessExit, Run, RunStatus
from app.domain.runs.ports import ProcessRunner, RunArtifacts, RunScheduler, RunsRepository
from app.services.runs import RunsService
from tests.unit.factories import CapabilityFactory, RunFactory, RunResultFactory, RunWorkspaceFactory

PYTHON = Path("/envs/abc/bin/python")
CAPABILITY_DIR = Path("/capabilities/abc")
PARAMS = {"text": "x"}


@pytest.fixture
def runs() -> AsyncMock:
    return AsyncMock(spec=RunsRepository)


@pytest.fixture
def capabilities() -> AsyncMock:
    return AsyncMock(spec=CapabilitiesRepository)


@pytest.fixture
def storage() -> MagicMock:
    storage = MagicMock(spec=CapabilityStorage)
    storage.get_capability_dir.return_value = CAPABILITY_DIR
    return storage


@pytest.fixture
def builder() -> MagicMock:
    builder = MagicMock(spec=EnvironmentBuilder)
    builder.get_python.return_value = PYTHON
    return builder


@pytest.fixture
def locks() -> MagicMock:
    locks = MagicMock(spec=CapabilityLocks)
    locks.lock.return_value = MagicMock()
    return locks


@pytest.fixture
def artifacts() -> AsyncMock:
    artifacts = AsyncMock(spec=RunArtifacts)
    artifacts.create_workspace.return_value = RunWorkspaceFactory.build()
    artifacts.read_result.return_value = RunResultFactory.build()
    return artifacts


@pytest.fixture
def processes() -> AsyncMock:
    processes = AsyncMock(spec=ProcessRunner)
    processes.run.return_value = ProcessExit(exit_code=0)
    return processes


@pytest.fixture
def scheduler() -> AsyncMock:
    return AsyncMock(spec=RunScheduler)


@pytest.fixture
def schema_validator() -> MagicMock:
    schema_validator = MagicMock(spec=SchemaValidator)
    schema_validator.validate.return_value = []
    return schema_validator


@pytest.fixture
def service(
    runs: AsyncMock,
    capabilities: AsyncMock,
    storage: MagicMock,
    builder: MagicMock,
    locks: MagicMock,
    artifacts: AsyncMock,
    processes: AsyncMock,
    scheduler: AsyncMock,
    schema_validator: MagicMock,
) -> RunsService:
    return RunsService(runs, capabilities, storage, builder, locks, artifacts, processes, scheduler, schema_validator)


@pytest.fixture
def capability(capabilities: AsyncMock) -> Capability:
    capability = capabilities.get.return_value = CapabilityFactory.build()
    return capability


def make_capability_mock(env_status: EnvStatus = EnvStatus.READY) -> MagicMock:
    capability = MagicMock(spec=Capability)
    capability.id = uuid4()
    capability.manifest = MagicMock()
    capability.env_status = env_status
    return capability


async def run_job(scheduler: AsyncMock) -> None:
    """Runs the job `start` handed to the scheduler, as the scheduler would in the background."""
    _, job = scheduler.submit.await_args.args
    await job()


def get_updated_run(runs: AsyncMock) -> Run:
    run: Run = runs.update.await_args.args[0]
    return run


class TestStart:
    @patch("app.services.runs.Run.create")
    async def test_success(
        self,
        create_mock: Mock,
        service: RunsService,
        runs: AsyncMock,
        capabilities: AsyncMock,
        locks: MagicMock,
        scheduler: AsyncMock,
        schema_validator: MagicMock,
    ) -> None:
        capability_id = uuid4()
        capability = capabilities.get.return_value = make_capability_mock()
        run = create_mock.return_value = RunFactory.build()
        order = Mock()
        order.attach_mock(runs.add, "add")
        order.attach_mock(scheduler.submit, "submit")

        result = await service.start(capability_id, PARAMS)

        assert result is run
        locks.lock.assert_called_once_with(capability_id)
        capabilities.get.assert_awaited_once_with(capability_id)
        schema_validator.validate.assert_called_once_with(capability.manifest.inputs, PARAMS)
        create_mock.assert_called_once_with(capability)
        assert order.mock_calls == [call.add(run), call.submit(run, scheduler.submit.await_args.args[1])]

    @patch("app.services.runs.Run.create")
    async def test_invalid_params(
        self,
        create_mock: Mock,
        service: RunsService,
        runs: AsyncMock,
        capabilities: AsyncMock,
        scheduler: AsyncMock,
        schema_validator: MagicMock,
    ) -> None:
        capabilities.get.return_value = make_capability_mock()
        schema_validator.validate.return_value = ["$: 'text' is a required property"]

        with pytest.raises(InvalidParamsError) as raised:
            await service.start(uuid4(), {})

        assert raised.value.errors == ["$: 'text' is a required property"]
        create_mock.assert_not_called()
        runs.add.assert_not_awaited()
        scheduler.submit.assert_not_awaited()

    @patch("app.services.runs.Run.create")
    async def test_capability_not_found(
        self, create_mock: Mock, service: RunsService, capabilities: AsyncMock, scheduler: AsyncMock
    ) -> None:
        capabilities.get.return_value = None

        with pytest.raises(CapabilityNotFoundError):
            await service.start(uuid4(), {})

        create_mock.assert_not_called()
        scheduler.submit.assert_not_awaited()

    @patch("app.services.runs.Run.create")
    async def test_environment_not_ready(
        self, create_mock: Mock, service: RunsService, capabilities: AsyncMock, scheduler: AsyncMock
    ) -> None:
        capability_id = uuid4()
        capabilities.get.return_value = make_capability_mock(EnvStatus.BUILDING)

        with pytest.raises(EnvironmentNotReadyError):
            await service.start(capability_id, PARAMS)

        create_mock.assert_not_called()
        scheduler.submit.assert_not_awaited()

    @patch("app.services.runs.Run.create")
    async def test_environment_build_failed(
        self,
        create_mock: Mock,
        service: RunsService,
        capabilities: AsyncMock,
        scheduler: AsyncMock,
    ) -> None:
        capability_id = uuid4()
        capabilities.get.return_value = make_capability_mock(EnvStatus.FAILED)

        with pytest.raises(EnvironmentBuildFailedError):
            await service.start(capability_id, PARAMS)

        create_mock.assert_not_called()
        scheduler.submit.assert_not_awaited()

    async def test_job_success(
        self,
        service: RunsService,
        capability: Capability,
        runs: AsyncMock,
        storage: MagicMock,
        builder: MagicMock,
        artifacts: AsyncMock,
        processes: AsyncMock,
        scheduler: AsyncMock,
    ) -> None:
        artifacts.read_result.return_value = RunResultFactory.build(error=None)
        workspace = artifacts.create_workspace.return_value

        run = await service.start(capability.id, PARAMS)
        await run_job(scheduler)

        artifacts.create_workspace.assert_awaited_once_with(capability.id, run.id)
        builder.get_python.assert_called_once_with(capability.id)
        storage.get_capability_dir.assert_called_once_with(capability)
        processes.run.assert_awaited_once_with(
            PYTHON, CAPABILITY_DIR / capability.manifest.entrypoint, workspace, PARAMS
        )
        artifacts.read_result.assert_awaited_once_with(workspace, 0, None)
        finished = get_updated_run(runs)
        assert finished.id == run.id
        assert finished.status is RunStatus.SUCCEEDED
        assert finished.result == artifacts.read_result.return_value

    async def test_job_runs_a_copy(
        self, service: RunsService, capability: Capability, runs: AsyncMock, scheduler: AsyncMock
    ) -> None:
        run = await service.start(capability.id, PARAMS)
        await run_job(scheduler)

        assert get_updated_run(runs) is not run
        assert run.status is RunStatus.RUNNING

    async def test_job_process_failed(
        self,
        service: RunsService,
        capability: Capability,
        artifacts: AsyncMock,
        processes: AsyncMock,
        scheduler: AsyncMock,
    ) -> None:
        processes.run.return_value = ProcessExit(exit_code=None, timed_out_after=5)

        await service.start(capability.id, PARAMS)
        await run_job(scheduler)

        artifacts.read_result.assert_awaited_once_with(
            artifacts.create_workspace.return_value, None, "timed out after 5s"
        )

    async def test_job_internal_error(
        self,
        service: RunsService,
        capability: Capability,
        runs: AsyncMock,
        processes: AsyncMock,
        scheduler: AsyncMock,
    ) -> None:
        processes.run.side_effect = RuntimeError("no such file: python")

        await service.start(capability.id, PARAMS)
        with pytest.raises(RuntimeError):
            await run_job(scheduler)

        failed = get_updated_run(runs)
        assert failed.status is RunStatus.FAILED
        assert failed.result is not None
        assert failed.result.error == "internal error: no such file: python"

    async def test_job_final_save_failed(
        self,
        service: RunsService,
        capability: Capability,
        runs: AsyncMock,
        scheduler: AsyncMock,
    ) -> None:
        runs.update.side_effect = [RuntimeError("db down"), None]

        run = await service.start(capability.id, PARAMS)
        with pytest.raises(RuntimeError, match="db down"):
            await run_job(scheduler)

        assert runs.update.await_count == 2
        failed = get_updated_run(runs)
        assert failed.id == run.id
        assert failed.status is RunStatus.FAILED
        assert failed.result is not None
        assert failed.result.error == "internal error: db down"

    async def test_job_failure_save_failed(
        self,
        service: RunsService,
        capability: Capability,
        runs: AsyncMock,
        scheduler: AsyncMock,
    ) -> None:
        runs.update.side_effect = RuntimeError("db down")

        await service.start(capability.id, PARAMS)
        with pytest.raises(RuntimeError, match="db down"):
            await run_job(scheduler)

        assert runs.update.await_count == 2


class TestFailInterrupted:
    async def test_success(self, service: RunsService, runs: AsyncMock) -> None:
        interrupted = runs.get_running.return_value = RunFactory.batch(2, status=RunStatus.RUNNING)

        await service.fail_interrupted()

        assert runs.update.await_args_list == [call(run) for run in interrupted]
        for run in interrupted:
            assert run.status is RunStatus.FAILED
            assert run.result is not None
            assert run.result.error == INTERRUPTED_ERROR

    async def test_none(self, service: RunsService, runs: AsyncMock) -> None:
        runs.get_running.return_value = []

        await service.fail_interrupted()

        runs.update.assert_not_awaited()


class TestGet:
    async def test_success(self, service: RunsService, runs: AsyncMock) -> None:
        run = runs.get.return_value = RunFactory.build()

        assert await service.get(run.capability_id, run.id) is run
        runs.get.assert_awaited_once_with(run.id)

    async def test_not_found(self, service: RunsService, runs: AsyncMock) -> None:
        runs.get.return_value = None

        with pytest.raises(RunNotFoundError):
            await service.get(uuid4(), uuid4())

    async def test_other_capability(self, service: RunsService, runs: AsyncMock) -> None:
        run = runs.get.return_value = RunFactory.build()

        with pytest.raises(RunNotFoundError):
            await service.get(uuid4(), run.id)


class TestGetByCapability:
    async def test_success(self, service: RunsService, runs: AsyncMock, capabilities: AsyncMock) -> None:
        capability_id = uuid4()
        capabilities.get.return_value = make_capability_mock()
        history = runs.get_by_capability.return_value = RunFactory.batch(2)

        assert await service.get_by_capability(capability_id, 20) == history
        runs.get_by_capability.assert_awaited_once_with(capability_id, 20)

    async def test_not_found(self, service: RunsService, runs: AsyncMock, capabilities: AsyncMock) -> None:
        capabilities.get.return_value = None

        with pytest.raises(CapabilityNotFoundError):
            await service.get_by_capability(uuid4(), 20)

        runs.get_by_capability.assert_not_awaited()


class TestGetOutputFile:
    @patch.object(RunsService, "get")
    async def test_success(self, get_mock: AsyncMock, service: RunsService, artifacts: AsyncMock) -> None:
        run = get_mock.return_value = RunFactory.build()
        artifacts.get_output_file.return_value = Path("/data/runs/chart.png")

        result = await service.get_output_file(run.capability_id, run.id, "chart.png")

        assert result == Path("/data/runs/chart.png")
        get_mock.assert_awaited_once_with(run.capability_id, run.id)
        artifacts.get_output_file.assert_awaited_once_with(run.capability_id, run.id, "chart.png")

    @patch.object(RunsService, "get")
    async def test_file_not_found(self, get_mock: AsyncMock, service: RunsService, artifacts: AsyncMock) -> None:
        run = get_mock.return_value = RunFactory.build()
        artifacts.get_output_file.return_value = None

        with pytest.raises(ArtifactNotFoundError):
            await service.get_output_file(run.capability_id, run.id, "../stdout.txt")

    @patch.object(RunsService, "get")
    async def test_run_not_found(self, get_mock: AsyncMock, service: RunsService, artifacts: AsyncMock) -> None:
        run_id = uuid4()
        get_mock.side_effect = RunNotFoundError(run_id)

        with pytest.raises(RunNotFoundError):
            await service.get_output_file(uuid4(), run_id, "chart.png")

        artifacts.get_output_file.assert_not_awaited()
