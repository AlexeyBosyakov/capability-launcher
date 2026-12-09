import asyncio
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.adapters.capabilities.uv.environment_builder import UvEnvironmentBuilder
from app.domain.capabilities.models import Capability, EnvBuildResult, EnvStatus
from app.domain.capabilities.ports import CapabilityStorage
from app.infra.process import ProcessResult
from tests.unit.factories import CapabilityFactory


@pytest.fixture
def storage(tmp_path: Path) -> MagicMock:
    storage = MagicMock(spec=CapabilityStorage)
    storage.get_capability_dir.return_value = tmp_path / "capability"
    return storage


@pytest.fixture
def builder(storage: MagicMock, tmp_path: Path) -> UvEnvironmentBuilder:
    return UvEnvironmentBuilder(storage, tmp_path / "envs", build_timeout_seconds=30)


@pytest.fixture
def capability() -> Capability:
    return CapabilityFactory.build()


def get_env_dir(capability: Capability, tmp_path: Path) -> Path:
    return tmp_path / "envs" / str(capability.id)


def make_env(capability: Capability, tmp_path: Path) -> Path:
    python = get_env_dir(capability, tmp_path) / "bin" / "python"
    python.parent.mkdir(parents=True)
    python.write_text("")
    return python


def fake_uv_sync(result: ProcessResult) -> Any:
    def create_env(env_dir: str) -> None:
        Path(env_dir, "bin").mkdir(parents=True, exist_ok=True)

    async def fake_run(*args: Any, env: dict[str, str], **kwargs: Any) -> ProcessResult:
        await asyncio.to_thread(create_env, env["UV_PROJECT_ENVIRONMENT"])
        return result

    return fake_run


def write_log(text: str, result: ProcessResult) -> Any:
    def write(log_path: Path) -> None:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        log_path.write_text(text)

    async def fake_run(*args: Any, stdout_path: Path, **kwargs: Any) -> ProcessResult:
        await asyncio.to_thread(write, stdout_path)
        return result

    return fake_run


class TestBuild:
    @patch.dict(
        "os.environ",
        {"VIRTUAL_ENV": "/host/venv", "UV_PROJECT_ENVIRONMENT": "/host/env", "HOME": "/home/x"},
    )
    @patch("app.adapters.capabilities.uv.environment_builder.run_process", new_callable=AsyncMock)
    async def test_success(
        self, run_process_mock: AsyncMock, builder: UvEnvironmentBuilder, capability: Capability, tmp_path: Path
    ) -> None:
        run_process_mock.side_effect = fake_uv_sync(ProcessResult(exit_code=0, timed_out=False))
        env_dir = get_env_dir(capability, tmp_path)

        environment = await builder.build(capability)

        assert environment == EnvBuildResult(status=EnvStatus.READY)
        assert run_process_mock.await_args is not None
        args, kwargs = run_process_mock.await_args
        assert args[0] == [
            "uv",
            "sync",
            "--project",
            str(tmp_path / "capability"),
            "--frozen",
            "--no-dev",
            "--no-install-project",
        ]
        assert kwargs["cwd"] == tmp_path / "capability"
        assert kwargs["env"]["UV_PROJECT_ENVIRONMENT"] == str(env_dir)
        assert kwargs["env"]["HOME"] == "/home/x"
        assert "VIRTUAL_ENV" not in kwargs["env"]
        assert kwargs["timeout_seconds"] == 30

    @patch("app.adapters.capabilities.uv.environment_builder.run_process", new_callable=AsyncMock)
    async def test_previous_env_is_removed(
        self, run_process_mock: AsyncMock, builder: UvEnvironmentBuilder, capability: Capability, tmp_path: Path
    ) -> None:
        leftover = get_env_dir(capability, tmp_path) / "lib" / "half-installed"
        leftover.parent.mkdir(parents=True)
        leftover.write_text("x")
        run_process_mock.side_effect = fake_uv_sync(ProcessResult(exit_code=0, timed_out=False))

        await builder.build(capability)

        assert not leftover.exists()

    @patch("app.adapters.capabilities.uv.environment_builder.run_process", new_callable=AsyncMock)
    async def test_build_failed(
        self, run_process_mock: AsyncMock, builder: UvEnvironmentBuilder, capability: Capability
    ) -> None:
        run_process_mock.side_effect = write_log(
            "error: no matching wheel\n", ProcessResult(exit_code=1, timed_out=False)
        )

        environment = await builder.build(capability)

        assert environment == EnvBuildResult(status=EnvStatus.FAILED, error="error: no matching wheel")

    @patch("app.adapters.capabilities.uv.environment_builder.run_process", new_callable=AsyncMock)
    async def test_timeout(
        self, run_process_mock: AsyncMock, builder: UvEnvironmentBuilder, capability: Capability
    ) -> None:
        run_process_mock.side_effect = write_log("Downloading numpy\n", ProcessResult(exit_code=None, timed_out=True))

        environment = await builder.build(capability)

        assert environment.status is EnvStatus.FAILED
        assert environment.error == "Downloading numpy\nuv sync timed out after 30s"

    @patch("app.adapters.capabilities.uv.environment_builder.MAX_ERROR_CHARS", 10)
    @patch("app.adapters.capabilities.uv.environment_builder.run_process", new_callable=AsyncMock)
    async def test_error_output_is_truncated(
        self, run_process_mock: AsyncMock, builder: UvEnvironmentBuilder, capability: Capability
    ) -> None:
        run_process_mock.side_effect = write_log("x" * 50 + "LAST LINE", ProcessResult(exit_code=2, timed_out=False))

        environment = await builder.build(capability)

        assert environment.error == "xLAST LINE"


class TestGetPython:
    def test_success(self, builder: UvEnvironmentBuilder, capability: Capability, tmp_path: Path) -> None:
        assert builder.get_python(capability.id) == get_env_dir(capability, tmp_path) / "bin" / "python"


class TestRemove:
    async def test_success(self, builder: UvEnvironmentBuilder, capability: Capability, tmp_path: Path) -> None:
        make_env(capability, tmp_path)
        build_log = tmp_path / "envs" / f"{capability.id}.build.log"
        build_log.write_text("log")

        await builder.remove(capability.id)

        assert not get_env_dir(capability, tmp_path).exists()
        assert not build_log.exists()

    async def test_other_capability_kept(
        self, builder: UvEnvironmentBuilder, capability: Capability, tmp_path: Path
    ) -> None:
        other = CapabilityFactory.build()
        make_env(capability, tmp_path)
        other_python = make_env(other, tmp_path)

        await builder.remove(capability.id)

        assert other_python.exists()

    async def test_missing(self, builder: UvEnvironmentBuilder, capability: Capability, tmp_path: Path) -> None:
        await builder.remove(capability.id)

        assert not get_env_dir(capability, tmp_path).exists()
