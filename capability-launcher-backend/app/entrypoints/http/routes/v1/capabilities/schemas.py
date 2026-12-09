from datetime import datetime
from typing import Any, Self
from uuid import UUID

from pydantic import Field

from app.domain.capabilities.models import Capability, CapabilityDetails, EnvStatus
from app.entrypoints.http.base_schema import BaseApiSchema


class ManifestForm(BaseApiSchema):
    """Manifest fields sent as form fields; they override `capability.yaml` from the files."""

    name: str | None = None
    entrypoint: str | None = None
    inputs: str | None = Field(default=None, description="JSON Schema of the params, as JSON")
    description: str | None = None

    def to_manifest(self) -> dict[str, Any] | None:
        return self.model_dump(exclude_none=True) or None


class UpdateCapabilityRequest(BaseApiSchema):
    force: bool = False


class DeleteCapabilityRequest(BaseApiSchema):
    force: bool = False


class CapabilitySummary(BaseApiSchema):
    id: UUID
    name: str
    description: str | None
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_domain(cls, capability: Capability) -> Self:
        return cls(
            id=capability.id,
            name=capability.manifest.name,
            description=capability.manifest.description,
            created_at=capability.created_at,
            updated_at=capability.updated_at,
        )


class CapabilityDetail(CapabilitySummary):
    entrypoint: str
    inputs: dict[str, Any]
    readme: str | None
    env_status: EnvStatus
    env_error: str | None

    @classmethod
    def from_details(cls, details: CapabilityDetails) -> Self:
        return cls(
            **CapabilitySummary.from_domain(details.capability).model_dump(),
            entrypoint=details.capability.manifest.entrypoint,
            inputs=details.capability.manifest.inputs,
            readme=details.readme,
            env_status=details.capability.env_status,
            env_error=details.capability.env_error,
        )


class CreateCapabilityResponse(BaseApiSchema):
    result: CapabilityDetail


class ListCapabilitiesResponse(BaseApiSchema):
    result: list[CapabilitySummary]


class GetCapabilityResponse(BaseApiSchema):
    result: CapabilityDetail


class UpdateCapabilityResponse(BaseApiSchema):
    result: CapabilityDetail
