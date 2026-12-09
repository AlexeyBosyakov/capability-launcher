from pathlib import Path

import pytest

from app.adapters.capabilities.filesystem.capability_storage import FsCapabilityStorage
from app.domain.capabilities.bundle import CapabilityFile
from tests.unit.factories import CapabilityFactory


@pytest.fixture
def storage(tmp_path: Path) -> FsCapabilityStorage:
    return FsCapabilityStorage(tmp_path)


class TestSave:
    async def test_success(self, storage: FsCapabilityStorage) -> None:
        capability = CapabilityFactory.build()
        files = [
            CapabilityFile(path="main.py", content=b"print(1)"),
            CapabilityFile(path="lib/util.py", content=b"x = 1"),
        ]

        await storage.save(capability, files)

        target = storage.get_capability_dir(capability)
        assert (target / "main.py").read_bytes() == b"print(1)"
        assert (target / "lib" / "util.py").read_bytes() == b"x = 1"
        assert [p.name for p in target.parent.iterdir()] == [target.name]

    async def test_replaces_previous_files(self, storage: FsCapabilityStorage) -> None:
        capability = CapabilityFactory.build()
        await storage.save(
            capability,
            [
                CapabilityFile(path="main.py", content=b"old"),
                CapabilityFile(path="obsolete.py", content=b""),
            ],
        )

        await storage.save(capability, [CapabilityFile(path="main.py", content=b"new")])

        target = storage.get_capability_dir(capability)
        assert sorted(p.name for p in target.iterdir()) == ["main.py"]
        assert (target / "main.py").read_bytes() == b"new"
        assert [p.name for p in target.parent.iterdir()] == [target.name]

    async def test_stale_staging_is_replaced(self, storage: FsCapabilityStorage) -> None:
        capability = CapabilityFactory.build()
        target = storage.get_capability_dir(capability)
        staging = target.with_name(f".{target.name}.tmp")
        staging.mkdir(parents=True)
        (staging / "leftover.py").write_text("old")

        await storage.save(capability, [CapabilityFile(path="main.py", content=b"")])

        assert sorted(p.name for p in target.iterdir()) == ["main.py"]
        assert not staging.exists()

    async def test_unsafe_path_keeps_previous_files(self, storage: FsCapabilityStorage) -> None:
        capability = CapabilityFactory.build()
        await storage.save(capability, [CapabilityFile(path="main.py", content=b"old")])
        files = [
            CapabilityFile(path="main.py", content=b"new"),
            CapabilityFile(path="../escape.py", content=b""),
        ]

        with pytest.raises(ValueError, match="unsafe path"):
            await storage.save(capability, files)

        target = storage.get_capability_dir(capability)
        assert (target / "main.py").read_bytes() == b"old"
        assert not target.with_name(f".{target.name}.tmp").exists()
        assert not (target.parent / "escape.py").exists()


class TestDelete:
    async def test_success(self, storage: FsCapabilityStorage) -> None:
        capability = CapabilityFactory.build()
        await storage.save(capability, [CapabilityFile(path="main.py", content=b"")])

        await storage.delete(capability)

        assert not storage.get_capability_dir(capability).exists()

    async def test_missing(self, storage: FsCapabilityStorage) -> None:
        capability = CapabilityFactory.build()

        await storage.delete(capability)

        assert not storage.get_capability_dir(capability).exists()


class TestReadReadme:
    async def test_success(self, storage: FsCapabilityStorage) -> None:
        capability = CapabilityFactory.build()
        await storage.save(capability, [CapabilityFile(path="README.md", content="# Grüße".encode())])

        assert await storage.read_readme(capability) == "# Grüße"

    async def test_missing(self, storage: FsCapabilityStorage) -> None:
        capability = CapabilityFactory.build()
        await storage.save(capability, [CapabilityFile(path="main.py", content=b"")])

        assert await storage.read_readme(capability) is None

    async def test_invalid_utf8(self, storage: FsCapabilityStorage) -> None:
        capability = CapabilityFactory.build()
        await storage.save(capability, [CapabilityFile(path="README.md", content=b"ok \xff")])

        assert await storage.read_readme(capability) == "ok �"


class TestGetCapabilityDir:
    def test_success(self, storage: FsCapabilityStorage, tmp_path: Path) -> None:
        capability = CapabilityFactory.build()

        assert storage.get_capability_dir(capability) == tmp_path / str(capability.id)
