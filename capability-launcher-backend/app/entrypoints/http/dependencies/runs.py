from fastapi import Request

from app.adapters.runs.postgres.runs import PostgresRunsRepository
from app.domain.runs.ports import ProcessRunner, RunArtifacts, RunScheduler, RunsRepository
from app.entrypoints.http.dependencies.infra import PostgresClientDep


def get_runs_repository(client: PostgresClientDep) -> RunsRepository:
    return PostgresRunsRepository(client)


def get_run_scheduler(request: Request) -> RunScheduler:
    scheduler: RunScheduler = request.app.state.run_scheduler
    return scheduler


def get_process_runner(request: Request) -> ProcessRunner:
    processes: ProcessRunner = request.app.state.process_runner
    return processes


def get_run_artifacts(request: Request) -> RunArtifacts:
    artifacts: RunArtifacts = request.app.state.run_artifacts
    return artifacts
