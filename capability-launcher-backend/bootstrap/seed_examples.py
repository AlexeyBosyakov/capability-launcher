import argparse
import asyncio
import sys
from pathlib import Path
from typing import Any

import httpx
import structlog

from app.adapters.capabilities.yaml.manifest_parser import YamlManifestParser
from app.domain.capabilities.bundle import IGNORED_PARTS, MANIFEST_FILE
from app.domain.capabilities.exceptions import ManifestSyntaxError
from app.infra.app_logging import setup_logging

logger = structlog.get_logger(__name__)

CAPABILITIES_PATH = "/api/v1/capabilities"
REQUEST_TIMEOUT_SECONDS = 60


class SeedError(Exception):
    pass


def find_examples(examples_dir: Path) -> list[Path]:
    return sorted(path for path in examples_dir.iterdir() if (path / MANIFEST_FILE).is_file())


def read_folder(folder: Path) -> list[tuple[str, bytes]]:
    return [
        (path.relative_to(folder).as_posix(), path.read_bytes())
        for path in sorted(folder.rglob("*"))
        if path.is_file() and not IGNORED_PARTS.intersection(path.relative_to(folder).parts)
    ]


def read_name(folder: Path) -> str | None:
    try:
        manifest: Any = YamlManifestParser().parse((folder / MANIFEST_FILE).read_bytes())
    except ManifestSyntaxError:
        return None
    name = manifest.get("name") if isinstance(manifest, dict) else None
    return name if isinstance(name, str) else None


async def get_published_names(client: httpx.AsyncClient) -> set[str]:
    response = await client.get(CAPABILITIES_PATH)
    if response.status_code != httpx.codes.OK:
        raise SeedError(f"listing capabilities failed: {response.status_code} {response.text}")
    return {capability["name"] for capability in response.json()["result"]}


async def publish(client: httpx.AsyncClient, folder: Path) -> None:
    files = await asyncio.to_thread(read_folder, folder)
    response = await client.post(CAPABILITIES_PATH, files=[("files", (path, content)) for path, content in files])
    if response.status_code == httpx.codes.UNPROCESSABLE_ENTITY:
        logger.error("example is invalid", example=folder.name, errors=response.json().get("errors"))
        return
    if response.status_code != httpx.codes.CREATED:
        raise SeedError(f"publishing {folder.name} failed: {response.status_code} {response.text}")
    logger.info("example published", example=folder.name, capability_id=response.json()["result"]["id"])


async def seed(examples_dir: Path, api_url: str) -> None:
    async with httpx.AsyncClient(base_url=api_url, timeout=REQUEST_TIMEOUT_SECONDS) as client:
        published = await get_published_names(client)
        for folder in await asyncio.to_thread(find_examples, examples_dir):
            if read_name(folder) in published:
                logger.info("example already published", example=folder.name)
                continue
            await publish(client, folder)


def main() -> None:
    parser = argparse.ArgumentParser(description="Publish the example capabilities that aren't published yet.")
    parser.add_argument("examples_dir", type=Path, nargs="?", default=Path("../examples"))
    parser.add_argument("--api-url", default="http://localhost:8000")
    args = parser.parse_args()
    setup_logging()
    try:
        asyncio.run(seed(args.examples_dir, args.api_url))
    except (SeedError, httpx.HTTPError) as error:
        logger.error("seeding failed", error=str(error))
        sys.exit(1)


if __name__ == "__main__":
    main()
