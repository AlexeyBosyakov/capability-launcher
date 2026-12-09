import asyncio
import shutil
from pathlib import Path
from uuid import UUID

import structlog

from app.domain.runs.models import RunResult, RunWorkspace
from app.domain.runs.ports import RunArtifacts
from app.infra.files import safe_join

logger = structlog.get_logger(__name__)

STDOUT_FILE = "stdout.txt"
STDERR_FILE = "stderr.txt"
OUTPUTS_DIR = "outputs"
MAX_CAPTURED_CHARS = 1024 * 1024


class FsRunArtifacts(RunArtifacts):
    """Run files live in `<runs_dir>/<capability_id>/<run_id>/`: stdout.txt, stderr.txt and outputs/."""

    def __init__(self, runs_dir: Path) -> None:
        self._runs_dir = runs_dir

    async def create_workspace(self, capability_id: UUID, run_id: UUID) -> RunWorkspace:
        workspace = self._get_workspace(capability_id, run_id)
        await asyncio.to_thread(workspace.outputs.mkdir, parents=True, exist_ok=True)
        return workspace

    async def read_result(self, workspace: RunWorkspace, exit_code: int | None, error: str | None) -> RunResult:
        return await asyncio.to_thread(self._read_result, workspace, exit_code, error)

    async def get_output_file(self, capability_id: UUID, run_id: UUID, name: str) -> Path | None:
        path = safe_join(self._get_workspace(capability_id, run_id).outputs, name)
        if path is None:
            logger.warning("output path outside run outputs rejected", run_id=str(run_id), name=name)
            return None
        if not path.is_file():
            logger.debug("output file not found", run_id=str(run_id), name=name)
            return None
        return path

    async def delete_capability_runs(self, capability_id: UUID) -> None:
        target = self._runs_dir / str(capability_id)
        await asyncio.to_thread(shutil.rmtree, target, True)
        logger.info("run files deleted", capability_id=str(capability_id), path=str(target))

    def _get_workspace(self, capability_id: UUID, run_id: UUID) -> RunWorkspace:
        root = self._runs_dir / str(capability_id) / str(run_id)
        return RunWorkspace(root=root, stdout=root / STDOUT_FILE, stderr=root / STDERR_FILE, outputs=root / OUTPUTS_DIR)

    def _read_result(self, workspace: RunWorkspace, exit_code: int | None, error: str | None) -> RunResult:
        return RunResult(
            exit_code=exit_code,
            output=self._read_text(workspace.stdout),
            logs=self._read_text(workspace.stderr),
            files=sorted(
                path.relative_to(workspace.outputs).as_posix()
                for path in workspace.outputs.rglob("*")
                if path.is_file()
            ),
            error=error,
        )

    def _read_text(self, path: Path) -> str:
        if not path.is_file():
            return ""
        text = path.read_text(encoding="utf-8", errors="replace")
        if len(text) > MAX_CAPTURED_CHARS:
            return text[:MAX_CAPTURED_CHARS] + f"\n[truncated: {len(text) - MAX_CAPTURED_CHARS} more characters]"
        return text
