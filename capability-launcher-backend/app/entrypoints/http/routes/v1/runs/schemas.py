from datetime import datetime
from typing import Any, Self
from urllib.parse import quote
from uuid import UUID

from pydantic import Field

from app.domain.runs.models import Run, RunStatus
from app.entrypoints.http.base_schema import BaseApiSchema


class StartRunRequest(BaseApiSchema):
    params: dict[str, Any] = Field(default_factory=dict)


class ListRunsRequest(BaseApiSchema):
    limit: int = Field(default=50, ge=1, le=200)


class RunFile(BaseApiSchema):
    name: str
    url: str


class RunDetail(BaseApiSchema):
    id: UUID
    capability_id: UUID
    status: RunStatus
    created_at: datetime
    exit_code: int | None
    output: str | None
    logs: str | None
    error: str | None
    files: list[RunFile]

    @classmethod
    def from_domain(cls, run: Run) -> Self:
        result = run.result
        return cls(
            id=run.id,
            capability_id=run.capability_id,
            status=run.status,
            created_at=run.created_at,
            exit_code=result.exit_code if result else None,
            output=result.output if result else None,
            logs=result.logs if result else None,
            error=result.error if result else None,
            files=[
                RunFile(
                    name=name,
                    url=f"/api/v1/capabilities/{run.capability_id}/runs/{run.id}/files/{quote(name)}",
                )
                for name in (result.files if result else [])
            ],
        )


class StartRunResponse(BaseApiSchema):
    result: RunDetail


class ListRunsResponse(BaseApiSchema):
    result: list[RunDetail]


class GetRunResponse(BaseApiSchema):
    result: RunDetail
