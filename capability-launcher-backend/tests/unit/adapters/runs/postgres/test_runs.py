from typing import Any
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from app.adapters.runs.postgres.runs import PostgresRunsRepository
from app.domain.runs.models import Run, RunStatus
from app.infra.postgres import PostgresClient
from tests.unit.adapters.sql import compile_sql
from tests.unit.factories import RunFactory, RunResultFactory

SELECT = "SELECT runs.id, runs.capability_id, runs.status, runs.result, runs.created_at FROM runs"


@pytest.fixture
def client() -> AsyncMock:
    return AsyncMock(spec=PostgresClient)


@pytest.fixture
def repository(client: AsyncMock) -> PostgresRunsRepository:
    return PostgresRunsRepository(client)


def make_finished_run() -> Run:
    return RunFactory.build(status=RunStatus.SUCCEEDED, result=RunResultFactory.build())


def to_row(run: Run) -> dict[str, Any]:
    return {
        "id": run.id,
        "capability_id": run.capability_id,
        "status": run.status.value,
        "result": run.result.model_dump(mode="json") if run.result is not None else None,
        "created_at": run.created_at,
    }


class TestAdd:
    async def test_success(self, repository: PostgresRunsRepository, client: AsyncMock) -> None:
        run = RunFactory.build()

        await repository.add(run)

        sql, params = compile_sql(client.execute.await_args.args[0])
        assert sql.startswith("INSERT INTO runs (id, capability_id, status, result, created_at)")
        assert params == to_row(run)


class TestUpdate:
    async def test_success(self, repository: PostgresRunsRepository, client: AsyncMock) -> None:
        run = make_finished_run()

        await repository.update(run)

        sql, params = compile_sql(client.execute.await_args.args[0])
        assert sql == "UPDATE runs SET status=%(status)s, result=%(result)s WHERE runs.id = %(id_1)s"
        row = to_row(run)
        assert params == {"status": "succeeded", "result": row["result"], "id_1": run.id}


class TestGet:
    async def test_success(self, repository: PostgresRunsRepository, client: AsyncMock) -> None:
        run = make_finished_run()
        client.fetch_all.return_value = [to_row(run)]

        assert await repository.get(run.id) == run

        sql, params = compile_sql(client.fetch_all.await_args.args[0])
        assert sql == f"{SELECT} WHERE runs.id = %(id_1)s"
        assert params == {"id_1": run.id}

    async def test_not_found(self, repository: PostgresRunsRepository, client: AsyncMock) -> None:
        client.fetch_all.return_value = []

        assert await repository.get(uuid4()) is None


class TestGetByCapability:
    async def test_success(self, repository: PostgresRunsRepository, client: AsyncMock) -> None:
        capability_id = uuid4()
        runs = [make_finished_run(), RunFactory.build(capability_id=capability_id)]
        client.fetch_all.return_value = [to_row(run) for run in runs]

        assert await repository.get_by_capability(capability_id, 10) == runs

        sql, params = compile_sql(client.fetch_all.await_args.args[0])
        assert sql == (
            f"{SELECT} WHERE runs.capability_id = %(capability_id_1)s ORDER BY runs.created_at DESC LIMIT %(param_1)s"
        )
        assert params == {"capability_id_1": capability_id, "param_1": 10}
