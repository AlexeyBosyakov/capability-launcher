import asyncio
import contextlib
import os
import signal
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import IO


@dataclass(frozen=True)
class ProcessResult:
    exit_code: int | None
    timed_out: bool


async def run_process(
    args: Sequence[str],
    *,
    cwd: Path,
    env: Mapping[str, str],
    stdout_path: Path,
    timeout_seconds: float,
    stderr_path: Path | None = None,
    stdin: bytes | None = None,
) -> ProcessResult:
    stdout_path.parent.mkdir(parents=True, exist_ok=True)
    with contextlib.ExitStack() as files:
        stdout = files.enter_context(stdout_path.open("ab"))
        stderr: IO[bytes] | int = asyncio.subprocess.STDOUT
        if stderr_path is not None:
            stderr_path.parent.mkdir(parents=True, exist_ok=True)
            stderr = files.enter_context(stderr_path.open("ab"))
        process = await asyncio.create_subprocess_exec(
            *args,
            cwd=cwd,
            env=dict(env),
            stdin=asyncio.subprocess.PIPE if stdin is not None else asyncio.subprocess.DEVNULL,
            stdout=stdout,
            stderr=stderr,
            start_new_session=True,
        )
        try:
            await asyncio.wait_for(_feed_and_wait(process, stdin), timeout=timeout_seconds)
        except TimeoutError:
            _kill_group(process)
            await process.wait()
            return ProcessResult(exit_code=process.returncode, timed_out=True)
        except BaseException:
            _kill_group(process)
            await process.wait()
            raise
    return ProcessResult(exit_code=process.returncode, timed_out=False)


async def _feed_and_wait(process: asyncio.subprocess.Process, stdin: bytes | None) -> None:
    if stdin is not None and process.stdin is not None:
        try:
            process.stdin.write(stdin)
            await process.stdin.drain()
        except BrokenPipeError, ConnectionResetError:
            pass
        finally:
            process.stdin.close()
    await process.wait()


def _kill_group(process: asyncio.subprocess.Process) -> None:
    with contextlib.suppress(ProcessLookupError):
        os.killpg(process.pid, signal.SIGKILL)
