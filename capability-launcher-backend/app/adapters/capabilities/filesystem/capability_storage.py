import asyncio
import shutil
from pathlib import Path

import structlog

from app.domain.capabilities.bundle import README_FILE, CapabilityFile
from app.domain.capabilities.models import Capability
from app.domain.capabilities.ports import CapabilityStorage
from app.infra.files import safe_join

logger = structlog.get_logger(__name__)


class FsCapabilityStorage(CapabilityStorage):
    def __init__(self, root: Path) -> None:
        self._root = root

    async def save(self, capability: Capability, files: list[CapabilityFile]) -> None:
        target = self.get_capability_dir(capability)
        await asyncio.to_thread(self._replace, target, files)
        logger.info(
            "capability files stored",
            capability_id=str(capability.id),
            files=len(files),
            bytes=sum(len(file.content) for file in files),
            path=str(target),
        )

    async def delete(self, capability: Capability) -> None:
        target = self.get_capability_dir(capability)
        await asyncio.to_thread(shutil.rmtree, target, True)
        logger.info("capability files deleted", capability_id=str(capability.id), path=str(target))

    async def read_readme(self, capability: Capability) -> str | None:
        readme = self.get_capability_dir(capability) / README_FILE
        if not readme.is_file():
            logger.debug("readme not found", capability_id=str(capability.id))
            return None
        return await asyncio.to_thread(readme.read_text, encoding="utf-8", errors="replace")

    def get_capability_dir(self, capability: Capability) -> Path:
        return self._root / str(capability.id)

    @staticmethod
    def _replace(target: Path, files: list[CapabilityFile]) -> None:
        staging = target.with_name(f".{target.name}.tmp")
        previous = target.with_name(f".{target.name}.old")
        shutil.rmtree(staging, ignore_errors=True)
        staging.mkdir(parents=True)
        try:
            for file in files:
                path = safe_join(staging, file.path)
                if path is None:
                    logger.warning("unsafe capability file path rejected", path=file.path)
                    raise ValueError(f"unsafe path: {file.path}")
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(file.content)
        except BaseException:
            shutil.rmtree(staging, ignore_errors=True)
            raise
        shutil.rmtree(previous, ignore_errors=True)
        if target.exists():
            target.rename(previous)
        staging.rename(target)
        shutil.rmtree(previous, ignore_errors=True)
