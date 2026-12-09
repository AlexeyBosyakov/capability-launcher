from typing import Any

from jsonschema import Draft202012Validator
from jsonschema.exceptions import SchemaError

from app.domain.capabilities.ports import SchemaValidator


class JsonSchemaValidator(SchemaValidator):
    def check_schema(self, schema: dict[str, Any]) -> list[str]:
        try:
            Draft202012Validator.check_schema(schema)
        except SchemaError as error:
            return [f"not a valid JSON Schema: {error.message}"]
        return []

    def validate(self, schema: dict[str, Any], instance: dict[str, Any]) -> list[str]:
        validator = Draft202012Validator(schema, format_checker=Draft202012Validator.FORMAT_CHECKER)
        errors = sorted(validator.iter_errors(instance), key=lambda error: error.json_path)
        return [f"{error.json_path}: {error.message}" for error in errors]
