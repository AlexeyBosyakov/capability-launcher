import asyncio
from logging.config import fileConfig

from alembic import context
from sqlalchemy.engine import Connection

from app.adapters.capabilities.postgres import tables as capability_tables
from app.adapters.runs.postgres import tables as run_tables
from app.infra.postgres import Base, PostgresClient, build_postgres_url
from app.infra.settings import PostgresConfig

TABLE_MODULES = (capability_tables, run_tables)

if context.config.config_file_name is not None:
    fileConfig(context.config.config_file_name)


def run_migrations_offline() -> None:
    context.configure(
        url=build_postgres_url(PostgresConfig.setup()).render_as_string(hide_password=False),
        target_metadata=Base.metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()


async def run_migrations_online() -> None:
    client = PostgresClient.setup(PostgresConfig.setup())
    try:
        async with client.begin_transaction() as connection:
            await connection.run_sync(do_run_migrations)
    finally:
        await client.close()


if context.is_offline_mode():
    run_migrations_offline()
else:
    asyncio.run(run_migrations_online())
