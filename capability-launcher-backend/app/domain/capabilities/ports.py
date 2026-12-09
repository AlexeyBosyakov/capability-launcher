from abc import ABC, abstractmethod
from collections.abc import Awaitable, Callable
from contextlib import AbstractAsyncContextManager
from pathlib import Path
from typing import Any
from uuid import UUID

from app.domain.capabilities.bundle import CapabilityFile
from app.domain.capabilities.models import Capability, EnvBuildResult, EnvStatus


class CapabilitiesRepository(ABC):
    @abstractmethod
    async def add(self, capability: Capability) -> None:
        raise NotImplementedError

    @abstractmethod
    async def update(self, capability: Capability) -> None:
        raise NotImplementedError

    @abstractmethod
    async def delete(self, capability_id: UUID) -> None:
        raise NotImplementedError

    @abstractmethod
    async def get(self, capability_id: UUID) -> Capability | None:
        raise NotImplementedError

    @abstractmethod
    async def get_all(self) -> list[Capability]:
        raise NotImplementedError

    @abstractmethod
    async def get_by_env_status(self, env_status: EnvStatus) -> list[Capability]:
        raise NotImplementedError

    @abstractmethod
    async def set_env_status(self, capability_id: UUID, env_status: EnvStatus, env_error: str | None) -> None:
        raise NotImplementedError

    @abstractmethod
    async def has_active_runs(self, capability_id: UUID) -> bool:
        raise NotImplementedError


class CapabilityStorage(ABC):
    @abstractmethod
    async def save(self, capability: Capability, files: list[CapabilityFile]) -> None:
        raise NotImplementedError

    @abstractmethod
    async def delete(self, capability: Capability) -> None:
        raise NotImplementedError

    @abstractmethod
    async def read_readme(self, capability: Capability) -> str | None:
        raise NotImplementedError

    @abstractmethod
    def get_capability_dir(self, capability: Capability) -> Path:
        raise NotImplementedError


class EnvironmentBuilder(ABC):
    """Builds and removes each capability's own environment."""

    @abstractmethod
    async def build(self, capability: Capability) -> EnvBuildResult:
        raise NotImplementedError

    @abstractmethod
    def get_python(self, capability_id: UUID) -> Path:
        raise NotImplementedError

    @abstractmethod
    async def remove(self, capability_id: UUID) -> None:
        raise NotImplementedError


class BuildScheduler(ABC):
    @abstractmethod
    async def submit(self, capability_id: UUID, job: Callable[[], Awaitable[None]]) -> None:
        raise NotImplementedError

    @abstractmethod
    async def cancel(self, capability_id: UUID) -> None:
        raise NotImplementedError


class CapabilityLocks(ABC):
    @abstractmethod
    def lock(self, capability_id: UUID) -> AbstractAsyncContextManager[None]:
        raise NotImplementedError


class SchemaValidator(ABC):
    """JSON Schema checks for a capability's `inputs` and the params sent to a run."""

    @abstractmethod
    def check_schema(self, schema: dict[str, Any]) -> list[str]:
        """Errors that make `schema` an invalid JSON Schema; empty when it is valid."""
        raise NotImplementedError

    @abstractmethod
    def validate(self, schema: dict[str, Any], instance: dict[str, Any]) -> list[str]:
        """Errors of `instance` against `schema`, as `<json path>: <message>`; empty when it is valid."""
        raise NotImplementedError


class ManifestParser(ABC):
    """Parses the content of a capability's manifest file."""

    @abstractmethod
    def parse(self, content: bytes) -> Any:
        """The parsed document; raises `ManifestSyntaxError` when the content cannot be parsed."""
        raise NotImplementedError
