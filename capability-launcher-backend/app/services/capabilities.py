from functools import partial
from typing import Any
from uuid import UUID

from app.domain.capabilities.bundle import CapabilityBundle, CapabilityFile
from app.domain.capabilities.exceptions import CapabilityBusyError, CapabilityNotFoundError, InvalidBundleError
from app.domain.capabilities.models import Capability, CapabilityDetails, EnvStatus
from app.domain.capabilities.ports import (
    BuildScheduler,
    CapabilitiesRepository,
    CapabilityLocks,
    CapabilityStorage,
    EnvironmentBuilder,
    ManifestParser,
    SchemaValidator,
)
from app.domain.runs.models import CancelReason
from app.domain.runs.ports import RunArtifacts, RunScheduler, RunsRepository


class CapabilitiesService:
    def __init__(
        self,
        repository: CapabilitiesRepository,
        storage: CapabilityStorage,
        builder: EnvironmentBuilder,
        build_scheduler: BuildScheduler,
        locks: CapabilityLocks,
        runs: RunsRepository,
        scheduler: RunScheduler,
        artifacts: RunArtifacts,
        schema_validator: SchemaValidator,
        manifest_parser: ManifestParser,
    ) -> None:
        self._repository = repository
        self._storage = storage
        self._builder = builder
        self._build_scheduler = build_scheduler
        self._locks = locks
        self._runs = runs
        self._scheduler = scheduler
        self._artifacts = artifacts
        self._schema_validator = schema_validator
        self._manifest_parser = manifest_parser

    async def create(
        self, files: list[CapabilityFile], manifest_fields: dict[str, Any] | None = None
    ) -> CapabilityDetails:
        bundle = self._create_bundle(files, manifest_fields)
        capability = Capability.create(bundle.manifest, bundle.env_hash)
        await self._storage.save(capability, bundle.files)
        await self._repository.add(capability)
        await self._start_build(capability)
        return await self._build_details(capability)

    async def update(
        self,
        capability_id: UUID,
        files: list[CapabilityFile],
        manifest_fields: dict[str, Any] | None = None,
        force: bool = False,
    ) -> CapabilityDetails:
        async with self._locks.lock(capability_id):
            current = await self.get(capability_id)
            bundle = self._create_bundle(files, manifest_fields)
            await self._stop_runs(capability_id, force, CancelReason.CAPABILITY_UPDATED)
            updated = current.replace(bundle.manifest, bundle.env_hash)
            rebuild = updated.env_hash != current.env_hash or current.env_status != EnvStatus.READY
            if rebuild:
                updated = updated.mark_building()
                await self._build_scheduler.cancel(capability_id)
            await self._storage.save(updated, bundle.files)
            await self._repository.update(updated)
            if rebuild:
                await self._start_build(updated)
            return await self._build_details(updated)

    async def delete(self, capability_id: UUID, force: bool = False) -> None:
        async with self._locks.lock(capability_id):
            current = await self.get(capability_id)
            await self._stop_runs(capability_id, force, CancelReason.CAPABILITY_DELETED)
            await self._build_scheduler.cancel(capability_id)
            await self._repository.delete(capability_id)
            await self._storage.delete(current)
            await self._artifacts.delete_capability_runs(capability_id)
            await self._builder.remove(capability_id)

    async def get_all(self) -> list[Capability]:
        return await self._repository.get_all()

    async def get(self, capability_id: UUID) -> Capability:
        capability = await self._repository.get(capability_id)
        if capability is None:
            raise CapabilityNotFoundError(capability_id)
        return capability

    async def get_details(self, capability_id: UUID) -> CapabilityDetails:
        return await self._build_details(await self.get(capability_id))

    async def resume_builds(self) -> None:
        for capability in await self._repository.get_by_env_status(EnvStatus.BUILDING):
            await self._start_build(capability)

    async def _start_build(self, capability: Capability) -> None:
        await self._build_scheduler.submit(capability.id, partial(self._build, capability))

    async def _build(self, capability: Capability) -> None:
        try:
            result = await self._builder.build(capability)
        except Exception as error:
            await self._repository.set_env_status(capability.id, EnvStatus.FAILED, f"internal error: {error}")
            raise
        await self._repository.set_env_status(capability.id, result.status, result.error)

    async def _build_details(self, capability: Capability) -> CapabilityDetails:
        return CapabilityDetails(
            capability=capability,
            readme=await self._storage.read_readme(capability),
        )

    def _create_bundle(self, files: list[CapabilityFile], manifest_fields: dict[str, Any] | None) -> CapabilityBundle:
        bundle = CapabilityBundle.from_files(files, self._manifest_parser, manifest_fields)
        if errors := self._schema_validator.check_schema(bundle.manifest.inputs):
            raise InvalidBundleError([f"inputs: {error}" for error in errors])
        return bundle

    async def _stop_runs(self, capability_id: UUID, force: bool, reason: CancelReason) -> None:
        if not force:
            if await self._repository.has_active_runs(capability_id):
                raise CapabilityBusyError(capability_id)
            return
        for run_id in await self._scheduler.cancel_capability_runs(capability_id):
            run = await self._runs.get(run_id)
            if run is not None and not run.status.is_final:
                run.fail(f"cancelled: {reason}")
                await self._runs.update(run)
