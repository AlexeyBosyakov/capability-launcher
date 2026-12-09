from uuid import UUID

import structlog
from sqlalchemy import RowMapping, delete, insert, select, update

from app.adapters.capabilities.postgres.tables import CapabilityRow
from app.adapters.runs.postgres.tables import RunRow
from app.domain.capabilities.models import Capability, CapabilityManifest, EnvStatus
from app.domain.capabilities.ports import CapabilitiesRepository
from app.domain.runs.models import RunStatus
from app.infra.postgres import PostgresClient

logger = structlog.get_logger(__name__)


class PostgresCapabilitiesRepository(CapabilitiesRepository):
    def __init__(self, client: PostgresClient) -> None:
        self._client = client

    async def add(self, capability: Capability) -> None:
        await self._client.execute(
            insert(CapabilityRow).values(
                id=capability.id,
                manifest=capability.manifest.model_dump(mode="json"),
                env_hash=capability.env_hash,
                env_status=capability.env_status.value,
                env_error=capability.env_error,
                created_at=capability.created_at,
                updated_at=capability.updated_at,
            )
        )
        logger.info("capability stored", capability_id=str(capability.id))

    async def update(self, capability: Capability) -> None:
        await self._client.execute(
            update(CapabilityRow)
            .where(CapabilityRow.id == capability.id)
            .values(
                manifest=capability.manifest.model_dump(mode="json"),
                env_hash=capability.env_hash,
                env_status=capability.env_status.value,
                env_error=capability.env_error,
                updated_at=capability.updated_at,
            )
        )
        logger.info("capability updated", capability_id=str(capability.id))

    async def delete(self, capability_id: UUID) -> None:
        await self._client.execute(delete(CapabilityRow).where(CapabilityRow.id == capability_id))
        logger.info("capability deleted", capability_id=str(capability_id))

    async def get(self, capability_id: UUID) -> Capability | None:
        rows = await self._client.fetch_all(select(CapabilityRow).where(CapabilityRow.id == capability_id))
        logger.debug("capability fetched", capability_id=str(capability_id), found=bool(rows))
        return self._to_domain(rows[0]) if rows else None

    async def get_all(self) -> list[Capability]:
        rows = await self._client.fetch_all(select(CapabilityRow).order_by(CapabilityRow.updated_at.desc()))
        logger.debug("capability catalog fetched", count=len(rows))
        return [self._to_domain(row) for row in rows]

    async def get_by_env_status(self, env_status: EnvStatus) -> list[Capability]:
        rows = await self._client.fetch_all(select(CapabilityRow).where(CapabilityRow.env_status == env_status.value))
        logger.debug("capabilities fetched by env status", env_status=env_status.value, count=len(rows))
        return [self._to_domain(row) for row in rows]

    async def set_env_status(self, capability_id: UUID, env_status: EnvStatus, env_error: str | None) -> None:
        await self._client.execute(
            update(CapabilityRow)
            .where(CapabilityRow.id == capability_id)
            .values(env_status=env_status.value, env_error=env_error)
        )
        logger.info("environment status saved", capability_id=str(capability_id), env_status=env_status.value)

    async def has_active_runs(self, capability_id: UUID) -> bool:
        rows = await self._client.fetch_all(
            select(RunRow.id)
            .where(RunRow.capability_id == capability_id, RunRow.status == RunStatus.RUNNING.value)
            .limit(1)
        )
        return bool(rows)

    @staticmethod
    def _to_domain(row: RowMapping) -> Capability:
        return Capability(
            id=row["id"],
            manifest=CapabilityManifest.model_validate(row["manifest"]),
            env_hash=row["env_hash"],
            env_status=EnvStatus(row["env_status"]),
            env_error=row["env_error"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )
