from pathlib import Path
from unittest.mock import Mock, patch
from uuid import uuid4

import pytest

from app.adapters.runs.filesystem.run_artifacts import FsRunArtifacts
from app.domain.runs.models import RunResult, RunWorkspace


@pytest.fixture
def artifacts(tmp_path: Path) -> FsRunArtifacts:
    return FsRunArtifacts(tmp_path)


def make_workspace(root: Path) -> RunWorkspace:
    (root / "outputs").mkdir(parents=True)
    return RunWorkspace(root=root, stdout=root / "stdout.txt", stderr=root / "stderr.txt", outputs=root / "outputs")


class TestCreateWorkspace:
    async def test_success(self, artifacts: FsRunArtifacts, tmp_path: Path) -> None:
        capability_id, run_id = uuid4(), uuid4()
        root = tmp_path / str(capability_id) / str(run_id)

        workspace = await artifacts.create_workspace(capability_id, run_id)

        assert workspace == RunWorkspace(
            root=root, stdout=root / "stdout.txt", stderr=root / "stderr.txt", outputs=root / "outputs"
        )
        assert workspace.outputs.is_dir()

    async def test_already_exists(self, artifacts: FsRunArtifacts) -> None:
        capability_id, run_id = uuid4(), uuid4()
        workspace = await artifacts.create_workspace(capability_id, run_id)
        (workspace.outputs / "kept.txt").write_text("x")

        assert await artifacts.create_workspace(capability_id, run_id) == workspace
        assert (workspace.outputs / "kept.txt").read_text() == "x"


class TestReadResult:
    async def test_success(self, artifacts: FsRunArtifacts, tmp_path: Path) -> None:
        workspace = make_workspace(tmp_path / "run")
        workspace.stdout.write_text("HELLO\n")
        workspace.stderr.write_text("progress\n")
        (workspace.outputs / "nested").mkdir()
        (workspace.outputs / "nested" / "data.csv").write_bytes(b"a,b")
        (workspace.outputs / "chart.png").write_bytes(b"png")

        result = await artifacts.read_result(workspace, 1, "exited with code 1")

        assert result == RunResult(
            exit_code=1,
            output="HELLO\n",
            logs="progress\n",
            files=["chart.png", "nested/data.csv"],
            error="exited with code 1",
        )

    async def test_nothing_written(self, artifacts: FsRunArtifacts, tmp_path: Path) -> None:
        workspace = make_workspace(tmp_path / "run")

        result = await artifacts.read_result(workspace, None, "timed out after 5s")

        assert result == RunResult(exit_code=None, output="", logs="", files=[], error="timed out after 5s")

    @patch("app.adapters.runs.filesystem.run_artifacts.MAX_CAPTURED_CHARS", 5)
    async def test_truncated(self, artifacts: FsRunArtifacts, tmp_path: Path) -> None:
        workspace = make_workspace(tmp_path / "run")
        workspace.stdout.write_text("0123456789")

        result = await artifacts.read_result(workspace, 0, None)

        assert result.output == "01234\n[truncated: 5 more characters]"


class TestGetOutputFile:
    @patch("app.adapters.runs.filesystem.run_artifacts.safe_join")
    async def test_success(self, safe_join_mock: Mock, artifacts: FsRunArtifacts, tmp_path: Path) -> None:
        capability_id, run_id = uuid4(), uuid4()
        file = tmp_path / "chart.png"
        file.write_bytes(b"png")
        safe_join_mock.return_value = file

        assert await artifacts.get_output_file(capability_id, run_id, "chart.png") == file
        safe_join_mock.assert_called_once_with(tmp_path / str(capability_id) / str(run_id) / "outputs", "chart.png")

    @patch("app.adapters.runs.filesystem.run_artifacts.safe_join")
    async def test_unsafe_path(self, safe_join_mock: Mock, artifacts: FsRunArtifacts) -> None:
        safe_join_mock.return_value = None

        assert await artifacts.get_output_file(uuid4(), uuid4(), "../stdout.txt") is None

    @patch("app.adapters.runs.filesystem.run_artifacts.safe_join")
    async def test_missing(self, safe_join_mock: Mock, artifacts: FsRunArtifacts, tmp_path: Path) -> None:
        safe_join_mock.return_value = tmp_path / "missing.png"

        assert await artifacts.get_output_file(uuid4(), uuid4(), "missing.png") is None

    @patch("app.adapters.runs.filesystem.run_artifacts.safe_join")
    async def test_directory(self, safe_join_mock: Mock, artifacts: FsRunArtifacts, tmp_path: Path) -> None:
        safe_join_mock.return_value = tmp_path

        assert await artifacts.get_output_file(uuid4(), uuid4(), "nested") is None


class TestDeleteCapabilityRuns:
    async def test_success(self, artifacts: FsRunArtifacts, tmp_path: Path) -> None:
        capability_id, other_id = uuid4(), uuid4()
        for owner in (capability_id, capability_id, other_id):
            workspace = await artifacts.create_workspace(owner, uuid4())
            (workspace.outputs / "out.txt").write_text("x")

        await artifacts.delete_capability_runs(capability_id)

        assert not (tmp_path / str(capability_id)).exists()
        assert (tmp_path / str(other_id)).is_dir()

    async def test_missing(self, artifacts: FsRunArtifacts, tmp_path: Path) -> None:
        capability_id = uuid4()

        await artifacts.delete_capability_runs(capability_id)

        assert not (tmp_path / str(capability_id)).exists()
