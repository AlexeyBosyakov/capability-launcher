from unittest.mock import ANY, AsyncMock, MagicMock, Mock, call, patch
from uuid import uuid4

import pytest

from app.domain.capabilities.exceptions import (
    CapabilityBusyError,
    CapabilityNotFoundError,
    InvalidBundleError,
)
from app.domain.capabilities.models import Capability, EnvBuildResult, EnvStatus
from app.domain.capabilities.ports import (
    BuildScheduler,
    CapabilitiesRepository,
    CapabilityLocks,
    CapabilityStorage,
    EnvironmentBuilder,
    ManifestParser,
    SchemaValidator,
)
from app.domain.runs.models import CancelReason, RunStatus
from app.domain.runs.ports import RunArtifacts, RunScheduler, RunsRepository
from app.services.capabilities import CapabilitiesService
from tests.unit.factories import (
    CapabilityBundleFactory,
    CapabilityFactory,
    CapabilityFileFactory,
    RunFactory,
)


@pytest.fixture
def repository() -> AsyncMock:
    repository = AsyncMock(spec=CapabilitiesRepository)
    repository.has_active_runs.return_value = False
    return repository


@pytest.fixture
def storage() -> MagicMock:
    storage = MagicMock(spec=CapabilityStorage)
    storage.read_readme.return_value = "# readme"
    return storage


@pytest.fixture
def builder() -> MagicMock:
    return MagicMock(spec=EnvironmentBuilder)


@pytest.fixture
def build_scheduler() -> AsyncMock:
    return AsyncMock(spec=BuildScheduler)


@pytest.fixture
def locks() -> MagicMock:
    locks = MagicMock(spec=CapabilityLocks)
    locks.lock.return_value = MagicMock()
    return locks


@pytest.fixture
def runs() -> AsyncMock:
    return AsyncMock(spec=RunsRepository)


@pytest.fixture
def scheduler() -> AsyncMock:
    scheduler = AsyncMock(spec=RunScheduler)
    scheduler.cancel_capability_runs.return_value = []
    return scheduler


@pytest.fixture
def artifacts() -> MagicMock:
    return MagicMock(spec=RunArtifacts)


@pytest.fixture
def schema_validator() -> MagicMock:
    schema_validator = MagicMock(spec=SchemaValidator)
    schema_validator.check_schema.return_value = []
    return schema_validator


@pytest.fixture
def manifest_parser() -> MagicMock:
    return MagicMock(spec=ManifestParser)


@pytest.fixture
def service(
    repository: AsyncMock,
    storage: MagicMock,
    builder: MagicMock,
    build_scheduler: AsyncMock,
    locks: MagicMock,
    runs: AsyncMock,
    scheduler: AsyncMock,
    artifacts: MagicMock,
    schema_validator: MagicMock,
    manifest_parser: MagicMock,
) -> CapabilitiesService:
    return CapabilitiesService(
        repository,
        storage,
        builder,
        build_scheduler,
        locks,
        runs,
        scheduler,
        artifacts,
        schema_validator,
        manifest_parser,
    )


def make_current_capability(env_hash: str = "old-hash", env_status: EnvStatus = EnvStatus.READY) -> MagicMock:
    capability = MagicMock(spec=Capability)
    capability.env_hash = env_hash
    capability.env_status = env_status
    return capability


class TestCreate:
    @patch("app.services.capabilities.Capability.create")
    @patch("app.services.capabilities.CapabilityBundle.from_files")
    async def test_success(
        self,
        from_files_mock: Mock,
        create_mock: Mock,
        service: CapabilitiesService,
        repository: AsyncMock,
        storage: MagicMock,
        build_scheduler: AsyncMock,
        schema_validator: MagicMock,
        manifest_parser: MagicMock,
    ) -> None:
        files = CapabilityFileFactory.batch(2)
        bundle = from_files_mock.return_value = CapabilityBundleFactory.build()
        capability = create_mock.return_value = CapabilityFactory.build()
        order = Mock()
        order.attach_mock(storage.save, "save")
        order.attach_mock(repository.add, "add")
        order.attach_mock(build_scheduler.submit, "submit")

        result = await service.create(files)

        from_files_mock.assert_called_once_with(files, manifest_parser, None)
        schema_validator.check_schema.assert_called_once_with(bundle.manifest.inputs)
        create_mock.assert_called_once_with(bundle.manifest, bundle.env_hash)
        assert order.mock_calls == [
            call.save(capability, bundle.files),
            call.add(capability),
            call.submit(capability.id, ANY),
        ]
        assert result.capability is capability
        assert result.readme == "# readme"

    @patch("app.services.capabilities.Capability.create")
    @patch("app.services.capabilities.CapabilityBundle.from_files")
    async def test_manifest_fields(
        self, from_files_mock: Mock, create_mock: Mock, service: CapabilitiesService, manifest_parser: MagicMock
    ) -> None:
        files = CapabilityFileFactory.batch(2)
        fields = {"name": "Via form", "entrypoint": "main.py", "inputs": '{"type": "object"}'}
        from_files_mock.return_value = CapabilityBundleFactory.build()
        create_mock.return_value = CapabilityFactory.build()

        await service.create(files, fields)

        from_files_mock.assert_called_once_with(files, manifest_parser, fields)

    @patch("app.services.capabilities.Capability.create")
    @patch("app.services.capabilities.CapabilityBundle.from_files")
    async def test_invalid_bundle(
        self,
        from_files_mock: Mock,
        create_mock: Mock,
        service: CapabilitiesService,
        repository: AsyncMock,
        storage: MagicMock,
    ) -> None:
        from_files_mock.side_effect = InvalidBundleError(["uv.lock is missing"])

        with pytest.raises(InvalidBundleError):
            await service.create(CapabilityFileFactory.batch(2))

        create_mock.assert_not_called()
        storage.save.assert_not_awaited()
        repository.add.assert_not_awaited()

    @patch("app.services.capabilities.Capability.create")
    @patch("app.services.capabilities.CapabilityBundle.from_files")
    async def test_invalid_inputs_schema(
        self,
        from_files_mock: Mock,
        create_mock: Mock,
        service: CapabilitiesService,
        repository: AsyncMock,
        storage: MagicMock,
        schema_validator: MagicMock,
    ) -> None:
        from_files_mock.return_value = CapabilityBundleFactory.build()
        schema_validator.check_schema.return_value = ["not a valid JSON Schema: 1 is not of type 'object'"]

        with pytest.raises(InvalidBundleError) as raised:
            await service.create(CapabilityFileFactory.batch(2))

        assert raised.value.errors == ["inputs: not a valid JSON Schema: 1 is not of type 'object'"]
        create_mock.assert_not_called()
        storage.save.assert_not_awaited()
        repository.add.assert_not_awaited()

    @patch("app.services.capabilities.Capability.create")
    @patch("app.services.capabilities.CapabilityBundle.from_files")
    async def test_storage_failure(
        self,
        from_files_mock: Mock,
        create_mock: Mock,
        service: CapabilitiesService,
        repository: AsyncMock,
        storage: MagicMock,
    ) -> None:
        from_files_mock.return_value = CapabilityBundleFactory.build()
        create_mock.return_value = CapabilityFactory.build()
        storage.save.side_effect = OSError("disk full")

        with pytest.raises(OSError, match="disk full"):
            await service.create(CapabilityFileFactory.batch(2))

        repository.add.assert_not_awaited()

    @patch("app.services.capabilities.Capability.create")
    @patch("app.services.capabilities.CapabilityBundle.from_files")
    async def test_build_job_success(
        self,
        from_files_mock: Mock,
        create_mock: Mock,
        service: CapabilitiesService,
        repository: AsyncMock,
        builder: MagicMock,
        build_scheduler: AsyncMock,
    ) -> None:
        from_files_mock.return_value = CapabilityBundleFactory.build()
        capability = create_mock.return_value = CapabilityFactory.build()
        builder.build.return_value = EnvBuildResult(status=EnvStatus.FAILED, error="uv failed")
        await service.create(CapabilityFileFactory.batch(2))

        await build_scheduler.submit.await_args.args[1]()

        builder.build.assert_awaited_once_with(capability)
        repository.set_env_status.assert_awaited_once_with(capability.id, EnvStatus.FAILED, "uv failed")

    @patch("app.services.capabilities.Capability.create")
    @patch("app.services.capabilities.CapabilityBundle.from_files")
    async def test_build_job_internal_error(
        self,
        from_files_mock: Mock,
        create_mock: Mock,
        service: CapabilitiesService,
        repository: AsyncMock,
        builder: MagicMock,
        build_scheduler: AsyncMock,
    ) -> None:
        from_files_mock.return_value = CapabilityBundleFactory.build()
        capability = create_mock.return_value = CapabilityFactory.build()
        builder.build.side_effect = OSError("disk full")
        await service.create(CapabilityFileFactory.batch(2))

        with pytest.raises(OSError, match="disk full"):
            await build_scheduler.submit.await_args.args[1]()

        repository.set_env_status.assert_awaited_once_with(capability.id, EnvStatus.FAILED, "internal error: disk full")


class TestUpdate:
    @patch("app.services.capabilities.CapabilityBundle.from_files")
    @patch.object(CapabilitiesService, "get")
    async def test_success(
        self,
        get_mock: AsyncMock,
        from_files_mock: Mock,
        service: CapabilitiesService,
        repository: AsyncMock,
        storage: MagicMock,
        builder: MagicMock,
        build_scheduler: AsyncMock,
        locks: MagicMock,
        scheduler: AsyncMock,
        schema_validator: MagicMock,
        manifest_parser: MagicMock,
    ) -> None:
        capability_id = uuid4()
        files = CapabilityFileFactory.batch(2)
        current = get_mock.return_value = make_current_capability()
        bundle = from_files_mock.return_value = CapabilityBundleFactory.build()
        updated = current.replace.return_value = CapabilityFactory.build(env_hash="old-hash")

        result = await service.update(capability_id, files)

        locks.lock.assert_called_once_with(capability_id)
        repository.has_active_runs.assert_awaited_once_with(capability_id)
        scheduler.cancel_capability_runs.assert_not_awaited()
        from_files_mock.assert_called_once_with(files, manifest_parser, None)
        schema_validator.check_schema.assert_called_once_with(bundle.manifest.inputs)
        current.replace.assert_called_once_with(bundle.manifest, bundle.env_hash)
        storage.save.assert_awaited_once_with(updated, bundle.files)
        repository.update.assert_awaited_once_with(updated)
        builder.remove.assert_not_awaited()
        build_scheduler.cancel.assert_not_awaited()
        build_scheduler.submit.assert_not_awaited()
        assert result.capability is updated
        assert result.readme == "# readme"

    @patch("app.services.capabilities.CapabilityBundle.from_files")
    @patch.object(CapabilitiesService, "get")
    async def test_dependencies_changed(
        self,
        get_mock: AsyncMock,
        from_files_mock: Mock,
        service: CapabilitiesService,
        repository: AsyncMock,
        storage: MagicMock,
        builder: MagicMock,
        build_scheduler: AsyncMock,
    ) -> None:
        capability_id = uuid4()
        current = get_mock.return_value = make_current_capability("old-hash")
        bundle = from_files_mock.return_value = CapabilityBundleFactory.build()
        updated = current.replace.return_value = CapabilityFactory.build(id=capability_id, env_hash="new-hash")
        building = updated.model_copy(update={"env_status": EnvStatus.BUILDING})
        order = Mock()
        order.attach_mock(build_scheduler.cancel, "cancel_build")
        order.attach_mock(storage.save, "save")
        order.attach_mock(repository.update, "update")
        order.attach_mock(build_scheduler.submit, "submit")

        result = await service.update(capability_id, CapabilityFileFactory.batch(2))

        assert order.mock_calls == [
            call.cancel_build(capability_id),
            call.save(building, bundle.files),
            call.update(building),
            call.submit(capability_id, ANY),
        ]
        builder.remove.assert_not_awaited()
        assert result.capability == building

    @patch("app.services.capabilities.CapabilityBundle.from_files")
    @patch.object(CapabilitiesService, "get")
    async def test_environment_not_ready(
        self,
        get_mock: AsyncMock,
        from_files_mock: Mock,
        service: CapabilitiesService,
        builder: MagicMock,
        build_scheduler: AsyncMock,
    ) -> None:
        capability_id = uuid4()
        current = get_mock.return_value = make_current_capability("old-hash", EnvStatus.FAILED)
        from_files_mock.return_value = CapabilityBundleFactory.build()
        current.replace.return_value = CapabilityFactory.build(id=capability_id, env_hash="old-hash")

        await service.update(capability_id, CapabilityFileFactory.batch(2))

        build_scheduler.cancel.assert_awaited_once_with(capability_id)
        build_scheduler.submit.assert_awaited_once_with(capability_id, ANY)
        builder.remove.assert_not_awaited()

    @patch("app.services.capabilities.CapabilityBundle.from_files")
    @patch.object(CapabilitiesService, "get")
    async def test_busy(
        self,
        get_mock: AsyncMock,
        from_files_mock: Mock,
        service: CapabilitiesService,
        repository: AsyncMock,
        storage: MagicMock,
    ) -> None:
        get_mock.return_value = make_current_capability()
        from_files_mock.return_value = CapabilityBundleFactory.build()
        repository.has_active_runs.return_value = True

        with pytest.raises(CapabilityBusyError):
            await service.update(uuid4(), CapabilityFileFactory.batch(2))

        from_files_mock.assert_called_once()
        storage.save.assert_not_awaited()
        repository.update.assert_not_awaited()

    @patch("app.services.capabilities.CapabilityBundle.from_files")
    @patch.object(CapabilitiesService, "get")
    async def test_force_invalid_bundle(
        self,
        get_mock: AsyncMock,
        from_files_mock: Mock,
        service: CapabilitiesService,
        repository: AsyncMock,
        scheduler: AsyncMock,
        storage: MagicMock,
    ) -> None:
        get_mock.return_value = make_current_capability()
        from_files_mock.side_effect = InvalidBundleError(["uv.lock is missing"])

        with pytest.raises(InvalidBundleError):
            await service.update(uuid4(), CapabilityFileFactory.batch(2), force=True)

        scheduler.cancel_capability_runs.assert_not_awaited()
        storage.save.assert_not_awaited()
        repository.update.assert_not_awaited()

    @patch("app.services.capabilities.CapabilityBundle.from_files")
    @patch.object(CapabilitiesService, "get")
    async def test_force(
        self,
        get_mock: AsyncMock,
        from_files_mock: Mock,
        service: CapabilitiesService,
        repository: AsyncMock,
        scheduler: AsyncMock,
        storage: MagicMock,
    ) -> None:
        capability_id = uuid4()
        current = get_mock.return_value = make_current_capability()
        bundle = from_files_mock.return_value = CapabilityBundleFactory.build()
        updated = current.replace.return_value = CapabilityFactory.build(env_hash="old-hash")
        order = Mock()
        order.attach_mock(scheduler.cancel_capability_runs, "cancel")
        order.attach_mock(storage.save, "save")

        await service.update(capability_id, CapabilityFileFactory.batch(2), force=True)

        repository.has_active_runs.assert_not_awaited()
        assert order.mock_calls[:2] == [
            call.cancel(capability_id),
            call.save(updated, bundle.files),
        ]

    @patch("app.services.capabilities.CapabilityBundle.from_files")
    @patch.object(CapabilitiesService, "get")
    async def test_force_fails_cancelled_runs(
        self,
        get_mock: AsyncMock,
        from_files_mock: Mock,
        service: CapabilitiesService,
        runs: AsyncMock,
        scheduler: AsyncMock,
    ) -> None:
        capability_id = uuid4()
        current = get_mock.return_value = make_current_capability()
        from_files_mock.return_value = CapabilityBundleFactory.build()
        current.replace.return_value = CapabilityFactory.build(env_hash="old-hash")
        cancelled = RunFactory.build(capability_id=capability_id)
        finished = RunFactory.build(capability_id=capability_id, status=RunStatus.SUCCEEDED)
        scheduler.cancel_capability_runs.return_value = [cancelled.id, finished.id, uuid4()]
        runs.get.side_effect = {cancelled.id: cancelled, finished.id: finished}.get

        await service.update(capability_id, CapabilityFileFactory.batch(2), force=True)

        assert cancelled.status is RunStatus.FAILED
        assert cancelled.result is not None
        assert cancelled.result.error == f"cancelled: {CancelReason.CAPABILITY_UPDATED}"
        assert finished.status is RunStatus.SUCCEEDED
        runs.update.assert_awaited_once_with(cancelled)

    @patch("app.services.capabilities.CapabilityBundle.from_files")
    @patch.object(CapabilitiesService, "get")
    async def test_not_found(
        self,
        get_mock: AsyncMock,
        from_files_mock: Mock,
        service: CapabilitiesService,
        storage: MagicMock,
        scheduler: AsyncMock,
    ) -> None:
        capability_id = uuid4()
        get_mock.side_effect = CapabilityNotFoundError(capability_id)

        with pytest.raises(CapabilityNotFoundError):
            await service.update(capability_id, CapabilityFileFactory.batch(2), force=True)

        scheduler.cancel_capability_runs.assert_not_awaited()
        from_files_mock.assert_not_called()
        storage.save.assert_not_awaited()

    @patch("app.services.capabilities.CapabilityBundle.from_files")
    @patch.object(CapabilitiesService, "get")
    async def test_invalid_bundle(
        self,
        get_mock: AsyncMock,
        from_files_mock: Mock,
        service: CapabilitiesService,
        storage: MagicMock,
        repository: AsyncMock,
    ) -> None:
        get_mock.return_value = make_current_capability()
        from_files_mock.side_effect = InvalidBundleError(["uv.lock is missing"])

        with pytest.raises(InvalidBundleError):
            await service.update(uuid4(), CapabilityFileFactory.batch(2))

        storage.save.assert_not_awaited()
        repository.update.assert_not_awaited()

    @patch("app.services.capabilities.CapabilityBundle.from_files")
    @patch.object(CapabilitiesService, "get")
    async def test_invalid_inputs_schema(
        self,
        get_mock: AsyncMock,
        from_files_mock: Mock,
        service: CapabilitiesService,
        storage: MagicMock,
        repository: AsyncMock,
        schema_validator: MagicMock,
    ) -> None:
        current = get_mock.return_value = make_current_capability()
        from_files_mock.return_value = CapabilityBundleFactory.build()
        schema_validator.check_schema.return_value = ["not a valid JSON Schema: 1 is not of type 'object'"]

        with pytest.raises(InvalidBundleError) as raised:
            await service.update(uuid4(), CapabilityFileFactory.batch(2))

        assert raised.value.errors == ["inputs: not a valid JSON Schema: 1 is not of type 'object'"]
        current.replace.assert_not_called()
        storage.save.assert_not_awaited()
        repository.update.assert_not_awaited()


class TestDelete:
    @patch.object(CapabilitiesService, "get")
    async def test_success(
        self,
        get_mock: AsyncMock,
        service: CapabilitiesService,
        repository: AsyncMock,
        storage: MagicMock,
        artifacts: MagicMock,
        builder: MagicMock,
        build_scheduler: AsyncMock,
        locks: MagicMock,
        scheduler: AsyncMock,
    ) -> None:
        capability_id = uuid4()
        current = get_mock.return_value = make_current_capability("old-hash")
        order = Mock()
        order.attach_mock(build_scheduler.cancel, "cancel_build")
        order.attach_mock(repository.delete, "delete_row")
        order.attach_mock(storage.delete, "delete_files")
        order.attach_mock(artifacts.delete_capability_runs, "delete_runs")
        order.attach_mock(builder.remove, "remove_env")

        await service.delete(capability_id)

        locks.lock.assert_called_once_with(capability_id)
        repository.has_active_runs.assert_awaited_once_with(capability_id)
        scheduler.cancel_capability_runs.assert_not_awaited()
        assert order.mock_calls == [
            call.cancel_build(capability_id),
            call.delete_row(capability_id),
            call.delete_files(current),
            call.delete_runs(capability_id),
            call.remove_env(capability_id),
        ]

    @patch.object(CapabilitiesService, "get")
    async def test_busy(
        self,
        get_mock: AsyncMock,
        service: CapabilitiesService,
        repository: AsyncMock,
        storage: MagicMock,
        artifacts: MagicMock,
    ) -> None:
        get_mock.return_value = make_current_capability()
        repository.has_active_runs.return_value = True

        with pytest.raises(CapabilityBusyError):
            await service.delete(uuid4())

        repository.delete.assert_not_awaited()
        storage.delete.assert_not_awaited()
        artifacts.delete_capability_runs.assert_not_awaited()

    @patch.object(CapabilitiesService, "get")
    async def test_force(
        self,
        get_mock: AsyncMock,
        service: CapabilitiesService,
        repository: AsyncMock,
        scheduler: AsyncMock,
    ) -> None:
        capability_id = uuid4()
        get_mock.return_value = make_current_capability()
        order = Mock()
        order.attach_mock(scheduler.cancel_capability_runs, "cancel")
        order.attach_mock(repository.delete, "delete_row")

        await service.delete(capability_id, force=True)

        repository.has_active_runs.assert_not_awaited()
        assert order.mock_calls == [
            call.cancel(capability_id),
            call.delete_row(capability_id),
        ]

    @patch.object(CapabilitiesService, "get")
    async def test_force_fails_cancelled_runs(
        self, get_mock: AsyncMock, service: CapabilitiesService, runs: AsyncMock, scheduler: AsyncMock
    ) -> None:
        capability_id = uuid4()
        get_mock.return_value = make_current_capability()
        cancelled = runs.get.return_value = RunFactory.build(capability_id=capability_id)
        scheduler.cancel_capability_runs.return_value = [cancelled.id]

        await service.delete(capability_id, force=True)

        runs.get.assert_awaited_once_with(cancelled.id)
        assert cancelled.result is not None
        assert cancelled.result.error == f"cancelled: {CancelReason.CAPABILITY_DELETED}"
        runs.update.assert_awaited_once_with(cancelled)

    @patch.object(CapabilitiesService, "get")
    async def test_not_found(
        self,
        get_mock: AsyncMock,
        service: CapabilitiesService,
        repository: AsyncMock,
        scheduler: AsyncMock,
    ) -> None:
        capability_id = uuid4()
        get_mock.side_effect = CapabilityNotFoundError(capability_id)

        with pytest.raises(CapabilityNotFoundError):
            await service.delete(capability_id, force=True)

        scheduler.cancel_capability_runs.assert_not_awaited()
        repository.delete.assert_not_awaited()


class TestGetAll:
    async def test_success(self, service: CapabilitiesService, repository: AsyncMock) -> None:
        capabilities = repository.get_all.return_value = CapabilityFactory.batch(2)

        assert await service.get_all() == capabilities

    async def test_empty(self, service: CapabilitiesService, repository: AsyncMock) -> None:
        repository.get_all.return_value = []

        assert await service.get_all() == []


class TestGet:
    async def test_success(self, service: CapabilitiesService, repository: AsyncMock) -> None:
        capability = repository.get.return_value = CapabilityFactory.build()

        assert await service.get(capability.id) is capability
        repository.get.assert_awaited_once_with(capability.id)

    async def test_not_found(self, service: CapabilitiesService, repository: AsyncMock) -> None:
        repository.get.return_value = None

        with pytest.raises(CapabilityNotFoundError):
            await service.get(uuid4())


class TestGetDetails:
    @patch.object(CapabilitiesService, "get")
    async def test_success(self, get_mock: AsyncMock, service: CapabilitiesService, storage: MagicMock) -> None:
        capability = get_mock.return_value = CapabilityFactory.build()

        result = await service.get_details(capability.id)

        get_mock.assert_awaited_once_with(capability.id)
        storage.read_readme.assert_awaited_once_with(capability)
        assert result.capability == capability
        assert result.readme == "# readme"

    @patch.object(CapabilitiesService, "get")
    async def test_not_found(self, get_mock: AsyncMock, service: CapabilitiesService, storage: MagicMock) -> None:
        capability_id = uuid4()
        get_mock.side_effect = CapabilityNotFoundError(capability_id)

        with pytest.raises(CapabilityNotFoundError):
            await service.get_details(capability_id)

        storage.read_readme.assert_not_awaited()


class TestResumeBuilds:
    async def test_success(
        self,
        service: CapabilitiesService,
        repository: AsyncMock,
        build_scheduler: AsyncMock,
    ) -> None:
        first, second = repository.get_by_env_status.return_value = CapabilityFactory.batch(2)

        await service.resume_builds()

        repository.get_by_env_status.assert_awaited_once_with(EnvStatus.BUILDING)
        assert build_scheduler.submit.await_args_list == [call(first.id, ANY), call(second.id, ANY)]

    async def test_empty(self, service: CapabilitiesService, repository: AsyncMock, build_scheduler: AsyncMock) -> None:
        repository.get_by_env_status.return_value = []

        await service.resume_builds()

        build_scheduler.submit.assert_not_awaited()
