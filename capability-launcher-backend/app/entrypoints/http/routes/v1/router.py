from fastapi import APIRouter

from app.entrypoints.http.routes.v1.capabilities.endpoints import router as capabilities_router
from app.entrypoints.http.routes.v1.runs.endpoints import router as runs_router

api_v1 = APIRouter(prefix="/api/v1")
api_v1.include_router(capabilities_router)
api_v1.include_router(runs_router)
