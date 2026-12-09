import pytest
from pydantic import ValidationError

from tests.unit.factories import CapabilityManifestFactory


class TestCapabilityManifestInputs:
    def test_success(self) -> None:
        inputs = {"type": "object", "required": ["region"], "properties": {"region": {"type": "string"}}}

        manifest = CapabilityManifestFactory.build(inputs=inputs)

        assert manifest.inputs == inputs

    def test_required_missing_from_properties(self) -> None:
        inputs = {"type": "object", "required": ["region", "since"], "properties": {"region": {"type": "string"}}}

        with pytest.raises(ValidationError, match="inputs has required fields missing from 'properties': since"):
            CapabilityManifestFactory.build(inputs=inputs)

    def test_required_without_properties(self) -> None:
        inputs = {"type": "object", "required": ["region"]}

        with pytest.raises(ValidationError, match="inputs has required fields missing from 'properties': region"):
            CapabilityManifestFactory.build(inputs=inputs)
