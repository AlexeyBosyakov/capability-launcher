import asyncio
import contextlib
from collections.abc import Awaitable, Callable
from uuid import UUID

import structlog

from app.domain.capabilities.ports import BuildScheduler

logger = structlog.get_logger(__name__)


class AsyncioBuildScheduler(BuildScheduler):
    def __init__(self, max_concurrent_builds: int) -> None:
        self._semaphore = asyncio.Semaphore(max_concurrent_builds)
        self._builds: dict[UUID, asyncio.Task[None]] = {}

    async def submit(self, capability_id: UUID, job: Callable[[], Awaitable[None]]) -> None:
        await self.cancel(capability_id)
        task = asyncio.create_task(self._run_guarded(capability_id, job), name=f"build-{capability_id}")
        self._builds[capability_id] = task
        task.add_done_callback(lambda done: self._forget(capability_id, done))
        logger.info("build submitted", capability_id=str(capability_id))

    async def cancel(self, capability_id: UUID) -> None:
        task = self._builds.get(capability_id)
        if task is None:
            return
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task
        logger.warning("build cancelled", capability_id=str(capability_id))

    async def shutdown(self) -> None:
        tasks = list(self._builds.values())
        if tasks:
            logger.warning("cancelling active builds", count=len(tasks))
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)

    def _forget(self, capability_id: UUID, task: asyncio.Task[None]) -> None:
        if self._builds.get(capability_id) is task:
            del self._builds[capability_id]

    async def _run_guarded(self, capability_id: UUID, job: Callable[[], Awaitable[None]]) -> None:
        with structlog.contextvars.bound_contextvars(capability_id=str(capability_id)):
            try:
                async with self._semaphore:
                    await job()
            except Exception:
                logger.exception("build crashed")
