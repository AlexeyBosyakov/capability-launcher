from uuid import UUID

from fastapi import APIRouter, Depends, status
from fastapi.responses import FileResponse

from app.entrypoints.http.dependencies.services import get_runs_service
from app.entrypoints.http.routes.v1.runs.schemas import (
    GetRunResponse,
    ListRunsRequest,
    ListRunsResponse,
    RunDetail,
    StartRunRequest,
    StartRunResponse,
)
from app.services.runs import RunsService

router = APIRouter(prefix="/capabilities/{capability_id}/runs", tags=["runs"])


@router.post("", status_code=status.HTTP_202_ACCEPTED)
async def start_run(
    capability_id: UUID, request: StartRunRequest, service: RunsService = Depends(get_runs_service)
) -> StartRunResponse:
    run = await service.start(capability_id, request.params)
    return StartRunResponse(result=RunDetail.from_domain(run))


@router.get("")
async def list_runs(
    capability_id: UUID,
    request: ListRunsRequest = Depends(),
    service: RunsService = Depends(get_runs_service),
) -> ListRunsResponse:
    runs = await service.get_by_capability(capability_id, request.limit)
    return ListRunsResponse(result=[RunDetail.from_domain(run) for run in runs])


@router.get("/{run_id}")
async def get_run(
    capability_id: UUID, run_id: UUID, service: RunsService = Depends(get_runs_service)
) -> GetRunResponse:
    run = await service.get(capability_id, run_id)
    return GetRunResponse(result=RunDetail.from_domain(run))


@router.get("/{run_id}/files/{name:path}")
async def get_run_file(
    capability_id: UUID, run_id: UUID, name: str, service: RunsService = Depends(get_runs_service)
) -> FileResponse:
    return FileResponse(await service.get_output_file(capability_id, run_id, name))
