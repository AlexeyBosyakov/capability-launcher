from typing import Any
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from app.adapters.capabilities.postgres.capabilities import PostgresCapabilitiesRepository
from app.domain.capabilities.models import Capability, EnvStatus
from app.infra.postgres import PostgresClient
from tests.unit.adapters.sql import compile_sql
from tests.unit.factories import CapabilityFactory

SELECT = (
    "SELECT capabilities.id, capabilities.manifest, capabilities.env_hash, capabilities.env_status, "
    "capabilities.env_error, capabilities.created_at, capabilities.updated_at FROM capabilities"
)


@pytest.fixture
def client() -> AsyncMock:
    return AsyncMock(spec=PostgresClient)


@pytest.fixture
def repository(client: AsyncMock) -> PostgresCapabilitiesRepository:
    return PostgresCapabilitiesRepository(client)


def to_row(capability: Capability) -> dict[str, Any]:
    return {
        "id": capability.id,
        "manifest": capability.manifest.model_dump(mode="json"),
        "env_hash": capability.env_hash,
        "env_status": capability.env_status.value,
        "env_error": capability.env_error,
        "created_at": capability.created_at,
        "updated_at": capability.updated_at,
    }


class TestAdd:
    async def test_success(self, repository: PostgresCapabilitiesRepository, client: AsyncMock) -> None:
        capability = CapabilityFactory.build()

        await repository.add(capability)

        sql, params = compile_sql(client.execute.await_args.args[0])
        assert sql.startswith("INSERT INTO capabilities")
        assert params == to_row(capability)


class TestUpdate:
    async def test_success(self, repository: PostgresCapabilitiesRepository, client: AsyncMock) -> None:
        capability = CapabilityFactory.build()

        await repository.update(capability)

        sql, params = compile_sql(client.execute.await_args.args[0])
        assert sql == (
            "UPDATE capabilities SET manifest=%(manifest)s, env_hash=%(env_hash)s, env_status=%(env_status)s, "
            "env_error=%(env_error)s, updated_at=%(updated_at)s WHERE capabilities.id = %(id_1)s"
        )
        row = to_row(capability)
        assert params == {
            "manifest": row["manifest"],
            "env_hash": row["env_hash"],
            "env_status": row["env_status"],
            "env_error": row["env_error"],
            "updated_at": row["updated_at"],
            "id_1": capability.id,
        }


class TestDelete:
    async def test_success(self, repository: PostgresCapabilitiesRepository, client: AsyncMock) -> None:
        capability_id = uuid4()

        await repository.delete(capability_id)

        sql, params = compile_sql(client.execute.await_args.args[0])
        assert sql == "DELETE FROM capabilities WHERE capabilities.id = %(id_1)s"
        assert params == {"id_1": capability_id}


class TestGet:
    async def test_success(self, repository: PostgresCapabilitiesRepository, client: AsyncMock) -> None:
        capability = CapabilityFactory.build()
        client.fetch_all.return_value = [to_row(capability)]

        assert await repository.get(capability.id) == capability

        sql, params = compile_sql(client.fetch_all.await_args.args[0])
        assert sql == f"{SELECT} WHERE capabilities.id = %(id_1)s"
        assert params == {"id_1": capability.id}

    async def test_not_found(self, repository: PostgresCapabilitiesRepository, client: AsyncMock) -> None:
        client.fetch_all.return_value = []

        assert await repository.get(uuid4()) is None


class TestGetAll:
    async def test_success(self, repository: PostgresCapabilitiesRepository, client: AsyncMock) -> None:
        capabilities = CapabilityFactory.batch(3)
        client.fetch_all.return_value = [to_row(capability) for capability in capabilities]

        assert await repository.get_all() == capabilities

        sql, _ = compile_sql(client.fetch_all.await_args.args[0])
        assert sql == f"{SELECT} ORDER BY capabilities.updated_at DESC"

    async def test_empty(self, repository: PostgresCapabilitiesRepository, client: AsyncMock) -> None:
        client.fetch_all.return_value = []

        assert await repository.get_all() == []


class TestGetByEnvStatus:
    async def test_success(self, repository: PostgresCapabilitiesRepository, client: AsyncMock) -> None:
        capabilities = CapabilityFactory.batch(2, env_status=EnvStatus.BUILDING)
        client.fetch_all.return_value = [to_row(capability) for capability in capabilities]

        assert await repository.get_by_env_status(EnvStatus.BUILDING) == capabilities

        sql, params = compile_sql(client.fetch_all.await_args.args[0])
        assert sql == f"{SELECT} WHERE capabilities.env_status = %(env_status_1)s"
        assert params == {"env_status_1": "building"}

    async def test_empty(self, repository: PostgresCapabilitiesRepository, client: AsyncMock) -> None:
        client.fetch_all.return_value = []

        assert await repository.get_by_env_status(EnvStatus.BUILDING) == []


class TestSetEnvStatus:
    async def test_success(self, repository: PostgresCapabilitiesRepository, client: AsyncMock) -> None:
        capability_id = uuid4()

        await repository.set_env_status(capability_id, EnvStatus.FAILED, "uv failed")

        sql, params = compile_sql(client.execute.await_args.args[0])
        assert sql == (
            "UPDATE capabilities SET env_status=%(env_status)s, env_error=%(env_error)s "
            "WHERE capabilities.id = %(id_1)s"
        )
        assert params == {"env_status": "failed", "env_error": "uv failed", "id_1": capability_id}


class TestHasActiveRuns:
    async def test_active(self, repository: PostgresCapabilitiesRepository, client: AsyncMock) -> None:
        capability_id = uuid4()
        client.fetch_all.return_value = [{"id": uuid4()}]

        assert await repository.has_active_runs(capability_id) is True

        sql, params = compile_sql(client.fetch_all.await_args.args[0])
        assert sql == (
            "SELECT runs.id FROM runs WHERE runs.capability_id = %(capability_id_1)s "
            "AND runs.status = %(status_1)s LIMIT %(param_1)s"
        )
        assert params == {"capability_id_1": capability_id, "status_1": "running", "param_1": 1}

    async def test_idle(self, repository: PostgresCapabilitiesRepository, client: AsyncMock) -> None:
        client.fetch_all.return_value = []

        assert await repository.has_active_runs(uuid4()) is False
