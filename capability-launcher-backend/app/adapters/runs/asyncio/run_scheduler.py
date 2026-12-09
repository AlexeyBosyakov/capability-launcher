import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from uuid import UUID

import structlog

from app.domain.runs.models import Run
from app.domain.runs.ports import RunScheduler

logger = structlog.get_logger(__name__)


@dataclass(frozen=True)
class _ScheduledRun:
    task: asyncio.Task[None]
    capability_id: UUID


class AsyncioRunScheduler(RunScheduler):
    """Runs each job as an asyncio task, at most `max_concurrent_runs` at a time."""

    def __init__(self, max_concurrent_runs: int) -> None:
        self._semaphore = asyncio.Semaphore(max_concurrent_runs)
        self._scheduled: dict[UUID, _ScheduledRun] = {}

    async def submit(self, run: Run, job: Callable[[], Awaitable[None]]) -> None:
        task = asyncio.create_task(self._run_guarded(run, job), name=f"run-{run.id}")
        self._scheduled[run.id] = _ScheduledRun(task=task, capability_id=run.capability_id)
        task.add_done_callback(lambda _: self._scheduled.pop(run.id, None))
        logger.info("run submitted", run_id=str(run.id), capability_id=str(run.capability_id))

    async def cancel_capability_runs(self, capability_id: UUID) -> list[UUID]:
        targets = {run_id: s.task for run_id, s in self._scheduled.items() if s.capability_id == capability_id}
        for task in targets.values():
            task.cancel()
        await asyncio.gather(*targets.values(), return_exceptions=True)
        if targets:
            logger.warning("runs cancelled", capability_id=str(capability_id), count=len(targets))
        return list(targets)

    async def shutdown(self) -> None:
        tasks = [scheduled.task for scheduled in self._scheduled.values()]
        if tasks:
            logger.warning("cancelling active runs", count=len(tasks))
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)

    async def _run_guarded(self, run: Run, job: Callable[[], Awaitable[None]]) -> None:
        with structlog.contextvars.bound_contextvars(run_id=str(run.id), capability_id=str(run.capability_id)):
            try:
                async with self._semaphore:
                    await job()
            except Exception:
                logger.exception("run crashed")
