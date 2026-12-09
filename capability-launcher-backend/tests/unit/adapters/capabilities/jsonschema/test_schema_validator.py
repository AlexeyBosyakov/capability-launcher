from app.adapters.capabilities.jsonschema.schema_validator import JsonSchemaValidator

SCHEMA = {
    "type": "object",
    "properties": {"text": {"type": "string"}, "count": {"type": "integer"}},
    "required": ["text"],
}


class TestJsonSchemaValidatorCheckSchema:
    def test_success(self) -> None:
        assert JsonSchemaValidator().check_schema(SCHEMA) == []

    def test_invalid_schema(self) -> None:
        errors = JsonSchemaValidator().check_schema({"type": "object", "properties": {"text": {"type": "text"}}})

        assert len(errors) == 1
        assert errors[0].startswith("not a valid JSON Schema: ")


class TestJsonSchemaValidatorValidate:
    def test_success(self) -> None:
        assert JsonSchemaValidator().validate(SCHEMA, {"text": "x", "count": 1}) == []

    def test_invalid_instance(self) -> None:
        errors = JsonSchemaValidator().validate(SCHEMA, {"count": "one"})

        assert errors == ["$: 'text' is a required property", "$.count: 'one' is not of type 'integer'"]

    def test_format_checked(self) -> None:
        schema = {"type": "object", "properties": {"email": {"type": "string", "format": "email"}}}

        assert JsonSchemaValidator().validate(schema, {"email": "not-an-email"}) == [
            "$.email: 'not-an-email' is not a 'email'"
        ]
