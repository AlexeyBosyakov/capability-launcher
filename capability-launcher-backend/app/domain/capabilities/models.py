import json
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any, Self
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator


class EnvStatus(StrEnum):
    BUILDING = "building"
    READY = "ready"
    FAILED = "failed"


class CapabilityManifest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(min_length=1)
    entrypoint: str = Field(min_length=1)
    inputs: dict[str, Any]
    description: str | None = None

    @field_validator("inputs", mode="before")
    @classmethod
    def _parse_inputs_json(cls, value: Any) -> Any:
        if not isinstance(value, str):
            return value
        try:
            return json.loads(value)
        except json.JSONDecodeError as error:
            raise ValueError(f"inputs is not valid JSON: {error.msg}") from error

    @field_validator("inputs")
    @classmethod
    def _validate_inputs_schema(cls, value: dict[str, Any]) -> dict[str, Any]:
        if value.get("type") != "object":
            raise ValueError("inputs must be a JSON Schema of type 'object'")
        properties = value.get("properties")
        properties = properties if isinstance(properties, dict) else {}
        required = value.get("required")
        required = required if isinstance(required, list) else []
        missing = [str(name) for name in required if not isinstance(name, str) or name not in properties]
        if missing:
            raise ValueError(f"inputs has required fields missing from 'properties': {', '.join(missing)}")
        return value


class Capability(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: UUID
    manifest: CapabilityManifest
    env_hash: str
    env_status: EnvStatus = EnvStatus.BUILDING
    env_error: str | None = None
    created_at: datetime
    updated_at: datetime

    @classmethod
    def create(cls, manifest: CapabilityManifest, env_hash: str) -> Self:
        now = datetime.now(UTC)
        return cls(id=uuid4(), manifest=manifest, env_hash=env_hash, created_at=now, updated_at=now)

    def replace(self, manifest: CapabilityManifest, env_hash: str) -> Self:
        return self.model_copy(update={"manifest": manifest, "env_hash": env_hash, "updated_at": datetime.now(UTC)})

    def mark_building(self) -> Self:
        return self.model_copy(update={"env_status": EnvStatus.BUILDING, "env_error": None})


class EnvBuildResult(BaseModel):
    model_config = ConfigDict(frozen=True)

    status: EnvStatus
    error: str | None = None


class CapabilityDetails(BaseModel):
    capability: Capability
    readme: str | None
