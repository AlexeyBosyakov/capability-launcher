from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, Response, UploadFile, status

from app.domain.capabilities.bundle import CapabilityFile
from app.entrypoints.http.dependencies.services import get_capabilities_service
from app.entrypoints.http.routes.v1.capabilities.schemas import (
    CapabilityDetail,
    CapabilitySummary,
    CreateCapabilityResponse,
    DeleteCapabilityRequest,
    GetCapabilityResponse,
    ListCapabilitiesResponse,
    ManifestForm,
    UpdateCapabilityRequest,
    UpdateCapabilityResponse,
)
from app.services.capabilities import CapabilitiesService

router = APIRouter(prefix="/capabilities", tags=["capabilities"])

UploadedFiles = Annotated[
    list[UploadFile],
    File(description="Capability files; filename = path relative to the capability root"),
]

ManifestFields = Annotated[ManifestForm, Form()]


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_capability(
    files: UploadedFiles,
    manifest: ManifestFields,
    service: CapabilitiesService = Depends(get_capabilities_service),
) -> CreateCapabilityResponse:
    capability = await service.create(await _read_files(files), manifest.to_manifest())
    return CreateCapabilityResponse(result=CapabilityDetail.from_details(capability))


@router.get("")
async def list_capabilities(
    service: CapabilitiesService = Depends(get_capabilities_service),
) -> ListCapabilitiesResponse:
    capabilities = await service.get_all()
    return ListCapabilitiesResponse(result=[CapabilitySummary.from_domain(capability) for capability in capabilities])


@router.get("/{capability_id}")
async def get_capability(
    capability_id: UUID, service: CapabilitiesService = Depends(get_capabilities_service)
) -> GetCapabilityResponse:
    capability = await service.get_details(capability_id)
    return GetCapabilityResponse(result=CapabilityDetail.from_details(capability))


@router.put("/{capability_id}")
async def update_capability(
    capability_id: UUID,
    files: UploadedFiles,
    manifest: ManifestFields,
    request: UpdateCapabilityRequest = Depends(),
    service: CapabilitiesService = Depends(get_capabilities_service),
) -> UpdateCapabilityResponse:
    details = await service.update(capability_id, await _read_files(files), manifest.to_manifest(), force=request.force)
    return UpdateCapabilityResponse(result=CapabilityDetail.from_details(details))


@router.delete("/{capability_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_capability(
    capability_id: UUID,
    request: DeleteCapabilityRequest = Depends(),
    service: CapabilitiesService = Depends(get_capabilities_service),
) -> Response:
    await service.delete(capability_id, force=request.force)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


async def _read_files(files: list[UploadFile]) -> list[CapabilityFile]:
    return [CapabilityFile(path=file.filename or "", content=await file.read()) for file in files]
