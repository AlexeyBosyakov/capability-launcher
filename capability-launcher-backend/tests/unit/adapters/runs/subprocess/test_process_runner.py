import json
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest

from app.adapters.runs.subprocess.process_runner import SubprocessRunner
from app.domain.runs.models import ProcessExit
from app.infra.process import ProcessResult
from tests.unit.factories import RunWorkspaceFactory

PYTHON = Path("/envs/abc/bin/python")
SCRIPT = Path("/capabilities/abc/main.py")
TIMEOUT = 5
PARAMS = {"text": "hello"}


@pytest.fixture
def runner() -> SubprocessRunner:
    return SubprocessRunner(timeout_seconds=TIMEOUT)


class TestSubprocessRunnerRun:
    @patch.dict("os.environ", {"POSTGRES_DB_PASSWORD": "host-secret", "PATH": "/usr/bin"})
    @patch("app.adapters.runs.subprocess.process_runner.run_process", new_callable=AsyncMock)
    async def test_success(self, run_process_mock: AsyncMock, runner: SubprocessRunner) -> None:
        run_process_mock.return_value = ProcessResult(exit_code=0, timed_out=False)
        workspace = RunWorkspaceFactory.build()

        assert await runner.run(PYTHON, SCRIPT, workspace, PARAMS) == ProcessExit(exit_code=0)

        assert run_process_mock.await_args is not None
        args, kwargs = run_process_mock.await_args
        assert args[0] == [str(PYTHON), str(SCRIPT)]
        assert kwargs["cwd"] == workspace.root
        assert kwargs["stdout_path"] == workspace.stdout
        assert kwargs["stderr_path"] == workspace.stderr
        assert kwargs["timeout_seconds"] == TIMEOUT
        assert json.loads(kwargs["stdin"]) == {"params": PARAMS}
        assert kwargs["env"] == {
            "PATH": "/usr/bin",
            "HOME": str(workspace.root),
            "LANG": "C.UTF-8",
            "PYTHONUNBUFFERED": "1",
            "PYTHONIOENCODING": "utf-8",
            "LAUNCHER_RUN_DIR": str(workspace.root),
            "LAUNCHER_OUTPUT_DIR": str(workspace.outputs),
        }

    @patch("app.adapters.runs.subprocess.process_runner.run_process", new_callable=AsyncMock)
    async def test_non_zero_exit(self, run_process_mock: AsyncMock, runner: SubprocessRunner) -> None:
        run_process_mock.return_value = ProcessResult(exit_code=1, timed_out=False)

        assert await runner.run(PYTHON, SCRIPT, RunWorkspaceFactory.build(), PARAMS) == ProcessExit(exit_code=1)

    @patch("app.adapters.runs.subprocess.process_runner.run_process", new_callable=AsyncMock)
    async def test_timeout(self, run_process_mock: AsyncMock, runner: SubprocessRunner) -> None:
        run_process_mock.return_value = ProcessResult(exit_code=None, timed_out=True)

        assert await runner.run(PYTHON, SCRIPT, RunWorkspaceFactory.build(), PARAMS) == ProcessExit(
            exit_code=None, timed_out_after=TIMEOUT
        )
