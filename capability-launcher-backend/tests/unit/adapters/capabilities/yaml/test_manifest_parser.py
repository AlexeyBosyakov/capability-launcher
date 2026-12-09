import pytest

from app.adapters.capabilities.yaml.manifest_parser import YamlManifestParser
from app.domain.capabilities.exceptions import ManifestSyntaxError


class TestYamlManifestParserParse:
    def test_success(self) -> None:
        content = b"name: Echo\nentrypoint: main.py\ninputs:\n  type: object\n"

        assert YamlManifestParser().parse(content) == {
            "name": "Echo",
            "entrypoint": "main.py",
            "inputs": {"type": "object"},
        }

    def test_not_a_mapping(self) -> None:
        assert YamlManifestParser().parse(b"- a\n- b\n") == ["a", "b"]

    def test_empty(self) -> None:
        assert YamlManifestParser().parse(b"") is None

    def test_invalid_yaml(self) -> None:
        with pytest.raises(ManifestSyntaxError, match=r"^invalid YAML: "):
            YamlManifestParser().parse(b"name: [unclosed\n")
