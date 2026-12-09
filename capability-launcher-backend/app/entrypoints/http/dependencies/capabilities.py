from fastapi import Request

from app.adapters.capabilities.jsonschema.schema_validator import JsonSchemaValidator
from app.adapters.capabilities.postgres.capabilities import PostgresCapabilitiesRepository
from app.adapters.capabilities.yaml.manifest_parser import YamlManifestParser
from app.domain.capabilities.ports import (
    BuildScheduler,
    CapabilitiesRepository,
    CapabilityLocks,
    CapabilityStorage,
    EnvironmentBuilder,
    ManifestParser,
    SchemaValidator,
)
from app.entrypoints.http.dependencies.infra import PostgresClientDep


def get_capabilities_repository(client: PostgresClientDep) -> CapabilitiesRepository:
    return PostgresCapabilitiesRepository(client)


def get_capability_storage(request: Request) -> CapabilityStorage:
    storage: CapabilityStorage = request.app.state.capability_storage
    return storage


def get_environment_builder(request: Request) -> EnvironmentBuilder:
    builder: EnvironmentBuilder = request.app.state.environment_builder
    return builder


def get_build_scheduler(request: Request) -> BuildScheduler:
    scheduler: BuildScheduler = request.app.state.build_scheduler
    return scheduler


def get_capability_locks(request: Request) -> CapabilityLocks:
    locks: CapabilityLocks = request.app.state.capability_locks
    return locks


def get_schema_validator() -> SchemaValidator:
    return JsonSchemaValidator()


def get_manifest_parser() -> ManifestParser:
    return YamlManifestParser()
