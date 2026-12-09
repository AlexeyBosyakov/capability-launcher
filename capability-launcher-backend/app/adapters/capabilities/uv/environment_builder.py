import asyncio
import os
import shutil
import time
from pathlib import Path
from uuid import UUID

import structlog

from app.domain.capabilities.models import Capability, EnvBuildResult, EnvStatus
from app.domain.capabilities.ports import CapabilityStorage, EnvironmentBuilder
from app.infra.process import run_process

logger = structlog.get_logger(__name__)

MAX_ERROR_CHARS = 4000


class UvEnvironmentBuilder(EnvironmentBuilder):
    """Each capability gets its own env in `<envs_dir>/<capability_id>/`."""

    def __init__(self, storage: CapabilityStorage, envs_dir: Path, build_timeout_seconds: int) -> None:
        self._storage = storage
        self._envs_dir = envs_dir
        self._build_timeout_seconds = build_timeout_seconds

    async def build(self, capability: Capability) -> EnvBuildResult:
        env_dir = self._get_env_dir(capability.id)
        log = logger.bind(env_hash=capability.env_hash, capability_id=str(capability.id))
        await asyncio.to_thread(shutil.rmtree, env_dir, True)
        log_path = self._get_build_log(capability.id)
        log_path.unlink(missing_ok=True)

        capability_dir = self._storage.get_capability_dir(capability)
        log.info("building environment", env_dir=str(env_dir))
        started = time.monotonic()
        result = await run_process(
            [
                "uv",
                "sync",
                "--project",
                str(capability_dir),
                "--frozen",
                "--no-dev",
                "--no-install-project",
            ],
            cwd=capability_dir,
            env=self._build_uv_env(env_dir),
            stdout_path=log_path,
            timeout_seconds=self._build_timeout_seconds,
        )
        duration = round(time.monotonic() - started, 3)
        if result.timed_out or result.exit_code != 0:
            log.warning(
                "environment build failed",
                exit_code=result.exit_code,
                timed_out=result.timed_out,
                duration_seconds=duration,
                build_log=str(log_path),
            )
            output = self._read_tail(log_path)
            if result.timed_out:
                output += f"\nuv sync timed out after {self._build_timeout_seconds}s"
            return EnvBuildResult(status=EnvStatus.FAILED, error=output)

        log.info("environment built", duration_seconds=duration)
        return EnvBuildResult(status=EnvStatus.READY)

    def get_python(self, capability_id: UUID) -> Path:
        return self._get_env_dir(capability_id) / "bin" / "python"

    async def remove(self, capability_id: UUID) -> None:
        env_dir = self._get_env_dir(capability_id)
        await asyncio.to_thread(shutil.rmtree, env_dir, True)
        self._get_build_log(capability_id).unlink(missing_ok=True)
        logger.info("environment removed", capability_id=str(capability_id), env_dir=str(env_dir))

    def _get_env_dir(self, capability_id: UUID) -> Path:
        return self._envs_dir / str(capability_id)

    def _get_build_log(self, capability_id: UUID) -> Path:
        return self._envs_dir / f"{capability_id}.build.log"

    @staticmethod
    def _build_uv_env(env_dir: Path) -> dict[str, str]:
        env = {key: value for key, value in os.environ.items() if key not in {"VIRTUAL_ENV", "UV_PROJECT_ENVIRONMENT"}}
        env["UV_PROJECT_ENVIRONMENT"] = str(env_dir)
        return env

    def _read_tail(self, path: Path) -> str:
        if not path.is_file():
            return ""
        return path.read_text(encoding="utf-8", errors="replace")[-MAX_ERROR_CHARS:].strip()
