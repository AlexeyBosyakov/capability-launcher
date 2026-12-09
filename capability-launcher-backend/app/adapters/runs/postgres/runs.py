from typing import Any
from uuid import UUID

import structlog
from sqlalchemy import RowMapping, insert, select, update

from app.adapters.runs.postgres.tables import RunRow
from app.domain.runs.models import Run, RunResult, RunStatus
from app.domain.runs.ports import RunsRepository
from app.infra.postgres import PostgresClient

logger = structlog.get_logger(__name__)


class PostgresRunsRepository(RunsRepository):
    def __init__(self, client: PostgresClient) -> None:
        self._client = client

    async def add(self, run: Run) -> None:
        await self._client.execute(
            insert(RunRow).values(
                id=run.id,
                capability_id=run.capability_id,
                status=run.status.value,
                result=self._dump_result(run),
                created_at=run.created_at,
            )
        )
        logger.info("run stored", run_id=str(run.id), capability_id=str(run.capability_id))

    async def update(self, run: Run) -> None:
        await self._client.execute(
            update(RunRow).where(RunRow.id == run.id).values(status=run.status.value, result=self._dump_result(run))
        )
        logger.debug("run updated", run_id=str(run.id), status=run.status.value)

    async def get(self, run_id: UUID) -> Run | None:
        rows = await self._client.fetch_all(select(RunRow).where(RunRow.id == run_id))
        logger.debug("run fetched", run_id=str(run_id), found=bool(rows))
        return self._to_domain(rows[0]) if rows else None

    async def get_by_capability(self, capability_id: UUID, limit: int) -> list[Run]:
        query = (
            select(RunRow).where(RunRow.capability_id == capability_id).order_by(RunRow.created_at.desc()).limit(limit)
        )
        rows = await self._client.fetch_all(query)
        logger.debug("run history fetched", capability_id=str(capability_id), count=len(rows))
        return [self._to_domain(row) for row in rows]

    async def get_running(self) -> list[Run]:
        rows = await self._client.fetch_all(select(RunRow).where(RunRow.status == RunStatus.RUNNING.value))
        logger.debug("running runs fetched", count=len(rows))
        return [self._to_domain(row) for row in rows]

    def _dump_result(self, run: Run) -> dict[str, Any] | None:
        return run.result.model_dump(mode="json") if run.result is not None else None

    def _to_domain(self, row: RowMapping) -> Run:
        return Run(
            id=row["id"],
            capability_id=row["capability_id"],
            status=RunStatus(row["status"]),
            result=RunResult.model_validate(row["result"]) if row["result"] is not None else None,
            created_at=row["created_at"],
        )
