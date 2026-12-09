from typing import Any

import yaml

from app.domain.capabilities.exceptions import ManifestSyntaxError
from app.domain.capabilities.ports import ManifestParser


class YamlManifestParser(ManifestParser):
    def parse(self, content: bytes) -> Any:
        try:
            return yaml.safe_load(content)
        except yaml.YAMLError as error:
            raise ManifestSyntaxError(f"invalid YAML: {error}") from error
