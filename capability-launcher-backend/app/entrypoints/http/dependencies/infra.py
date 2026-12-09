from typing import Annotated

from fastapi import Depends, Request

from app.infra.postgres import PostgresClient


def get_postgres_client(request: Request) -> PostgresClient:
    client: PostgresClient = request.app.state.postgres_client
    return client


PostgresClientDep = Annotated[PostgresClient, Depends(get_postgres_client)]
