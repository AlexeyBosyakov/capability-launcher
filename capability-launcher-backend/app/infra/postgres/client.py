from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager
from typing import Self

from sqlalchemy import URL, Executable, text
from sqlalchemy.engine import RowMapping
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine, create_async_engine

from app.infra.settings import PostgresConfig


class PostgresClient:
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    @classmethod
    def setup(cls, config: PostgresConfig) -> Self:
        url = build_postgres_url(config)
        engine = create_async_engine(url, connect_args={"options": "-c timezone=UTC"})
        return cls(engine)

    async def check_connectivity(self) -> None:
        async with self._engine.connect() as conn:
            await conn.execute(text("SELECT 1"))

    async def fetch_all(self, query: Executable) -> Sequence[RowMapping]:
        async with self._engine.connect() as conn:
            result = await conn.execute(query)
            return result.mappings().all()

    async def execute(self, statement: Executable) -> None:
        async with self._engine.begin() as conn:
            await conn.execute(statement)

    async def close(self) -> None:
        await self._engine.dispose()

    @asynccontextmanager
    async def begin_transaction(self) -> AsyncIterator[AsyncConnection]:
        async with self._engine.begin() as conn:
            yield conn


def build_postgres_url(config: PostgresConfig) -> URL:
    return URL.create(
        drivername="postgresql+psycopg",
        username=config.db_user,
        password=config.db_password,
        host=config.db_host,
        port=config.db_port,
        database=config.db_name,
    )
