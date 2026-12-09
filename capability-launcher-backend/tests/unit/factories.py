from pathlib import Path
from uuid import uuid4

from polyfactory import Use
from polyfactory.factories.pydantic_factory import ModelFactory

from app.domain.capabilities.bundle import CapabilityBundle, CapabilityFile
from app.domain.capabilities.models import Capability, CapabilityManifest, EnvStatus
from app.domain.runs.models import Run, RunResult, RunStatus, RunWorkspace


class CapabilityManifestFactory(ModelFactory[CapabilityManifest]):
    __allow_none_optionals__ = False

    entrypoint = "main.py"
    inputs = Use(lambda: {"type": "object", "properties": {"text": {"type": "string"}}})


class CapabilityFactory(ModelFactory[Capability]):
    manifest = Use(CapabilityManifestFactory.build)
    env_status = EnvStatus.READY
    env_error = None


class CapabilityFileFactory(ModelFactory[CapabilityFile]):
    pass


class CapabilityBundleFactory(ModelFactory[CapabilityBundle]):
    manifest = Use(CapabilityManifestFactory.build)
    files = Use(CapabilityFileFactory.batch, 3)


class RunFactory(ModelFactory[Run]):
    capability_id = Use(uuid4)
    status = RunStatus.RUNNING
    result = None


class RunResultFactory(ModelFactory[RunResult]):
    exit_code = 0
    error = None


class RunWorkspaceFactory(ModelFactory[RunWorkspace]):
    root = Use(lambda: Path("/runs") / str(uuid4()))
    stdout = Use(lambda: Path("/runs") / str(uuid4()) / "stdout.txt")
    stderr = Use(lambda: Path("/runs") / str(uuid4()) / "stderr.txt")
    outputs = Use(lambda: Path("/runs") / str(uuid4()) / "outputs")
