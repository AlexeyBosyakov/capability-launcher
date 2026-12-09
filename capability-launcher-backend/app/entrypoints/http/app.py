from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.adapters.capabilities.asyncio.build_scheduler import AsyncioBuildScheduler
from app.adapters.capabilities.asyncio.locks import AsyncioCapabilityLocks
from app.adapters.capabilities.filesystem.capability_storage import FsCapabilityStorage
from app.adapters.capabilities.jsonschema.schema_validator import JsonSchemaValidator
from app.adapters.capabilities.postgres.capabilities import PostgresCapabilitiesRepository
from app.adapters.capabilities.uv.environment_builder import UvEnvironmentBuilder
from app.adapters.capabilities.yaml.manifest_parser import YamlManifestParser
from app.adapters.runs.asyncio.run_scheduler import AsyncioRunScheduler
from app.adapters.runs.filesystem.run_artifacts import FsRunArtifacts
from app.adapters.runs.postgres.runs import PostgresRunsRepository
from app.adapters.runs.subprocess.process_runner import SubprocessRunner
from app.entrypoints.http.exception_handlers import register_exception_handlers
from app.entrypoints.http.middlewares import catch_unhandled_exceptions
from app.entrypoints.http.routes.health import router as health_router
from app.entrypoints.http.routes.v1.router import api_v1
from app.infra.postgres import PostgresClient
from app.infra.settings import ServiceSettings
from app.services.capabilities import CapabilitiesService
from app.services.runs import RunsService


@asynccontextmanager
async def manage_lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = ServiceSettings.setup()
    data_dir = settings.data_dir.resolve()

    client = PostgresClient.setup(settings.postgres)
    storage = FsCapabilityStorage(data_dir / "capabilities")
    artifacts = FsRunArtifacts(data_dir / "runs")
    builder = UvEnvironmentBuilder(storage, data_dir / "envs", settings.env_build_timeout_seconds)
    build_scheduler = AsyncioBuildScheduler(settings.max_concurrent_builds)
    locks = AsyncioCapabilityLocks()
    scheduler = AsyncioRunScheduler(settings.max_concurrent_runs)
    processes = SubprocessRunner(settings.run_timeout_seconds)

    app.state.postgres_client = client
    app.state.capability_storage = storage
    app.state.environment_builder = builder
    app.state.build_scheduler = build_scheduler
    app.state.capability_locks = locks
    app.state.run_artifacts = artifacts
    app.state.run_scheduler = scheduler
    app.state.process_runner = processes
    try:
        capabilities = PostgresCapabilitiesRepository(client)
        runs = PostgresRunsRepository(client)
        schema_validator = JsonSchemaValidator()
        await RunsService(
            runs, capabilities, storage, builder, locks, artifacts, processes, scheduler, schema_validator
        ).fail_interrupted()
        await CapabilitiesService(
            capabilities,
            storage,
            builder,
            build_scheduler,
            locks,
            runs,
            scheduler,
            artifacts,
            schema_validator,
            YamlManifestParser(),
        ).resume_builds()
        yield
    finally:
        await scheduler.shutdown()
        await build_scheduler.shutdown()
        await client.close()


def create_app(settings: ServiceSettings) -> FastAPI:
    app = FastAPI(title="Capability Launcher", lifespan=manage_lifespan)

    app.include_router(api_v1)
    app.include_router(health_router)

    register_exception_handlers(app)
    app.middleware("http")(catch_unhandled_exceptions)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    return app
