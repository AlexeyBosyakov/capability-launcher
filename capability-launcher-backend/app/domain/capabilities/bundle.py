import hashlib
from pathlib import PurePosixPath
from typing import TYPE_CHECKING, Any, Self

from pydantic import BaseModel, ValidationError

from app.domain.capabilities.exceptions import InvalidBundleError, ManifestSyntaxError
from app.domain.capabilities.models import CapabilityManifest

if TYPE_CHECKING:
    from app.domain.capabilities.ports import ManifestParser

MANIFEST_FILE = "capability.yaml"
PYPROJECT_FILE = "pyproject.toml"
LOCK_FILE = "uv.lock"
README_FILE = "README.md"
MAX_FILES = 200
MAX_TOTAL_BYTES = 20 * 1024 * 1024
IGNORED_PARTS = frozenset({"__pycache__", ".venv", ".git", ".DS_Store", ".idea"})


class CapabilityFile(BaseModel):
    path: str
    content: bytes


class CapabilityBundle(BaseModel):
    manifest: CapabilityManifest
    files: list[CapabilityFile]
    env_hash: str

    @classmethod
    def from_files(
        cls,
        files: list[CapabilityFile],
        manifest_parser: ManifestParser,
        manifest_fields: dict[str, Any] | None = None,
    ) -> Self:
        errors: list[str] = []
        normalized = _normalize_paths(files, errors)
        if errors:
            raise InvalidBundleError(errors)

        manifest_file = normalized.pop(MANIFEST_FILE, None)
        if len(normalized) > MAX_FILES:
            errors.append(f"too many files: {len(normalized)} (max {MAX_FILES})")
        total_bytes = sum(len(content) for content in normalized.values())
        if total_bytes > MAX_TOTAL_BYTES:
            errors.append(f"files too large: {total_bytes} bytes (max {MAX_TOTAL_BYTES})")
        for required in (PYPROJECT_FILE, LOCK_FILE):
            if required not in normalized:
                errors.append(f"{required} is missing")

        if manifest_fields:
            manifest = _validate_manifest(manifest_fields, "", errors)
        elif manifest_file is not None:
            manifest = _parse_manifest_file(manifest_file, manifest_parser, errors)
        else:
            manifest = None
            errors.append(f"manifest is missing: send it as form fields or as {MANIFEST_FILE}")
        if manifest is not None and manifest.entrypoint not in normalized:
            errors.append(f"entrypoint '{manifest.entrypoint}' is missing")

        if errors or manifest is None:
            raise InvalidBundleError(errors)

        return cls(
            manifest=manifest,
            files=[CapabilityFile(path=path, content=content) for path, content in sorted(normalized.items())],
            env_hash=_compute_env_hash(normalized[PYPROJECT_FILE], normalized[LOCK_FILE]),
        )


def _normalize_paths(files: list[CapabilityFile], errors: list[str]) -> dict[str, bytes]:
    if not files:
        errors.append("no files uploaded")
        return {}

    paths: list[tuple[PurePosixPath, bytes]] = []
    for file in files:
        path = PurePosixPath(file.path.replace("\\", "/"))
        if path.is_absolute() or not path.parts or any(part in ("", ".", "..") for part in path.parts):
            errors.append(f"invalid path: '{file.path}'")
            continue
        if IGNORED_PARTS.intersection(path.parts):
            continue
        paths.append((path, file.content))

    top_levels = {path.parts[0] for path, _ in paths}
    if len(top_levels) == 1 and all(len(path.parts) > 1 for path, _ in paths):
        paths = [(PurePosixPath(*path.parts[1:]), content) for path, content in paths]

    normalized: dict[str, bytes] = {}
    for path, content in paths:
        key = path.as_posix()
        if key in normalized:
            errors.append(f"duplicate path: '{key}'")
        normalized[key] = content
    return normalized


def _parse_manifest_file(content: bytes, parser: ManifestParser, errors: list[str]) -> CapabilityManifest | None:
    try:
        data = parser.parse(content)
    except ManifestSyntaxError as error:
        errors.append(f"{MANIFEST_FILE}: {error}")
        return None
    if not isinstance(data, dict):
        errors.append(f"{MANIFEST_FILE}: must be a mapping")
        return None
    return _validate_manifest(data, f"{MANIFEST_FILE}: ", errors)


def _validate_manifest(data: dict[str, Any], prefix: str, errors: list[str]) -> CapabilityManifest | None:
    try:
        return CapabilityManifest.model_validate(data)
    except ValidationError as error:
        for detail in error.errors():
            location = ".".join(str(part) for part in detail["loc"]) or "<root>"
            errors.append(f"{prefix}{location}: {detail['msg']}")
        return None


def _compute_env_hash(pyproject: bytes, lock: bytes) -> str:
    digest = hashlib.sha256()
    for content in (pyproject, lock):
        digest.update(len(content).to_bytes(8, "big"))
        digest.update(content)
    return digest.hexdigest()
