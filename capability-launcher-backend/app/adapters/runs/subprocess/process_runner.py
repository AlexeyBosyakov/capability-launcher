import json
import os
import time
from pathlib import Path
from typing import Any

import structlog

from app.domain.runs.models import ProcessExit, RunWorkspace
from app.domain.runs.ports import ProcessRunner
from app.infra.process import run_process

logger = structlog.get_logger(__name__)


class SubprocessRunner(ProcessRunner):
    """Runs `<python> <script>` with a minimal environment, the params as JSON on stdin and a timeout."""

    def __init__(self, timeout_seconds: int) -> None:
        self._timeout_seconds = timeout_seconds

    async def run(self, python: Path, script: Path, workspace: RunWorkspace, params: dict[str, Any]) -> ProcessExit:
        logger.info("process started", script=str(script), timeout_seconds=self._timeout_seconds)
        started = time.monotonic()
        result = await run_process(
            [str(python), str(script)],
            cwd=workspace.root,
            env=self._build_child_env(workspace),
            stdout_path=workspace.stdout,
            stderr_path=workspace.stderr,
            timeout_seconds=self._timeout_seconds,
            stdin=json.dumps({"params": params}).encode(),
        )
        process = ProcessExit(
            exit_code=result.exit_code,
            timed_out_after=self._timeout_seconds if result.timed_out else None,
        )
        finished = logger.info if process.error is None else logger.warning
        finished(
            "process finished",
            exit_code=process.exit_code,
            error=process.error,
            duration_seconds=round(time.monotonic() - started, 3),
        )
        return process

    def _build_child_env(self, workspace: RunWorkspace) -> dict[str, str]:
        return {
            "PATH": os.environ.get("PATH", "/usr/local/bin:/usr/bin:/bin"),
            "HOME": str(workspace.root),
            "LANG": "C.UTF-8",
            "PYTHONUNBUFFERED": "1",
            "PYTHONIOENCODING": "utf-8",
            "LAUNCHER_RUN_DIR": str(workspace.root),
            "LAUNCHER_OUTPUT_DIR": str(workspace.outputs),
        }
