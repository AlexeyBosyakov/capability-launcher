from fastapi import Depends

from app.domain.capabilities.ports import (
    BuildScheduler,
    CapabilitiesRepository,
    CapabilityLocks,
    CapabilityStorage,
    EnvironmentBuilder,
    ManifestParser,
    SchemaValidator,
)
from app.domain.runs.ports import ProcessRunner, RunArtifacts, RunScheduler, RunsRepository
from app.entrypoints.http.dependencies.capabilities import (
    get_build_scheduler,
    get_capabilities_repository,
    get_capability_locks,
    get_capability_storage,
    get_environment_builder,
    get_manifest_parser,
    get_schema_validator,
)
from app.entrypoints.http.dependencies.runs import (
    get_process_runner,
    get_run_artifacts,
    get_run_scheduler,
    get_runs_repository,
)
from app.services.capabilities import CapabilitiesService
from app.services.runs import RunsService


def get_capabilities_service(
    repository: CapabilitiesRepository = Depends(get_capabilities_repository),
    storage: CapabilityStorage = Depends(get_capability_storage),
    builder: EnvironmentBuilder = Depends(get_environment_builder),
    build_scheduler: BuildScheduler = Depends(get_build_scheduler),
    locks: CapabilityLocks = Depends(get_capability_locks),
    runs: RunsRepository = Depends(get_runs_repository),
    scheduler: RunScheduler = Depends(get_run_scheduler),
    artifacts: RunArtifacts = Depends(get_run_artifacts),
    schema_validator: SchemaValidator = Depends(get_schema_validator),
    manifest_parser: ManifestParser = Depends(get_manifest_parser),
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


def get_runs_service(
    runs: RunsRepository = Depends(get_runs_repository),
    capabilities: CapabilitiesRepository = Depends(get_capabilities_repository),
    storage: CapabilityStorage = Depends(get_capability_storage),
    builder: EnvironmentBuilder = Depends(get_environment_builder),
    locks: CapabilityLocks = Depends(get_capability_locks),
    artifacts: RunArtifacts = Depends(get_run_artifacts),
    processes: ProcessRunner = Depends(get_process_runner),
    scheduler: RunScheduler = Depends(get_run_scheduler),
    schema_validator: SchemaValidator = Depends(get_schema_validator),
) -> RunsService:
    return RunsService(runs, capabilities, storage, builder, locks, artifacts, processes, scheduler, schema_validator)
