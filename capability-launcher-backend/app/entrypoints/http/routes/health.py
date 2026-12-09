from fastapi import APIRouter

from app.entrypoints.http.dependencies.infra import PostgresClientDep

router = APIRouter(tags=["health"])


@router.get("/health")
async def check_health(client: PostgresClientDep) -> dict[str, str]:
    await client.check_connectivity()
    return {"status": "ok"}
