import asyncio
from collections.abc import Awaitable, Callable
from unittest.mock import MagicMock, patch
from uuid import uuid4

import pytest
import structlog

from app.adapters.runs.asyncio.run_scheduler import AsyncioRunScheduler
from app.domain.runs.models import Run
from tests.unit.factories import RunFactory


@pytest.fixture
def scheduler() -> AsyncioRunScheduler:
    return AsyncioRunScheduler(max_concurrent_runs=2)


async def finish(run: Run) -> None:
    await asyncio.gather(*[task for task in asyncio.all_tasks() if task.get_name() == f"run-{run.id}"])


class TestAsyncioRunSchedulerSubmit:
    async def test_success(self, scheduler: AsyncioRunScheduler) -> None:
        run = RunFactory.build()
        seen: list[dict[str, object]] = []

        async def run_job() -> None:
            seen.append(structlog.contextvars.get_contextvars())

        await scheduler.submit(run, run_job)
        await finish(run)

        assert seen == [{"run_id": str(run.id), "capability_id": str(run.capability_id)}]

    async def test_concurrency_limit(self) -> None:
        scheduler = AsyncioRunScheduler(max_concurrent_runs=1)
        release = asyncio.Event()
        running = peak = 0

        async def run_job() -> None:
            nonlocal running, peak
            running += 1
            peak = max(peak, running)
            await release.wait()
            running -= 1

        first, second = RunFactory.build(), RunFactory.build()
        await scheduler.submit(first, run_job)
        await scheduler.submit(second, run_job)
        await asyncio.sleep(0.05)
        started_before_release = peak
        release.set()
        await finish(first)
        await finish(second)

        assert started_before_release == 1
        assert peak == 1

    @patch("app.adapters.runs.asyncio.run_scheduler.logger")
    async def test_exception(self, logger_mock: MagicMock, scheduler: AsyncioRunScheduler) -> None:
        run = RunFactory.build()

        async def run_job() -> None:
            raise RuntimeError("boom")

        await scheduler.submit(run, run_job)
        await finish(run)

        logger_mock.exception.assert_called_once_with("run crashed")


class TestAsyncioRunSchedulerCancelCapabilityRuns:
    async def test_success(self, scheduler: AsyncioRunScheduler) -> None:
        capability_id = uuid4()
        cancelled, untouched = RunFactory.build(capability_id=capability_id), RunFactory.build()
        started = asyncio.Event()
        release = asyncio.Event()
        finished: list[Run] = []

        def make_blocking_job(run: Run) -> Callable[[], Awaitable[None]]:
            async def run_job() -> None:
                started.set()
                await release.wait()
                finished.append(run)

            return run_job

        await scheduler.submit(cancelled, make_blocking_job(cancelled))
        await scheduler.submit(untouched, make_blocking_job(untouched))
        await started.wait()

        assert await scheduler.cancel_capability_runs(capability_id) == [cancelled.id]

        release.set()
        await finish(untouched)
        assert finished == [untouched]

    async def test_nothing_running(self, scheduler: AsyncioRunScheduler) -> None:
        assert await scheduler.cancel_capability_runs(uuid4()) == []


class TestAsyncioRunSchedulerShutdown:
    async def test_success(self, scheduler: AsyncioRunScheduler) -> None:
        run = RunFactory.build()
        started = asyncio.Event()

        async def wait_forever() -> None:
            started.set()
            await asyncio.Event().wait()

        await scheduler.submit(run, wait_forever)
        await started.wait()

        await scheduler.shutdown()

        assert not [task for task in asyncio.all_tasks() if task.get_name() == f"run-{run.id}"]

    async def test_nothing_running(self, scheduler: AsyncioRunScheduler) -> None:
        await scheduler.shutdown()
