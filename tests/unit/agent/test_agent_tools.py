import pytest
from pydantic import ValidationError

from app.modules.agent.domain.tool_call import AgentToolCall, AgentToolResult

CALL = {"call_id": "call-1", "tool_name": "search"}
RESULT = {**CALL, "success": True}


def assert_single_error(exc: ValidationError, loc: tuple, error_type: str) -> None:
    errors = exc.errors()
    assert len(errors) == 1
    assert errors[0]["loc"] == loc
    assert errors[0]["type"] == error_type



@pytest.mark.parametrize(
    ("model", "valid"), [(AgentToolCall, CALL), (AgentToolResult, RESULT)]
)
class TestSharedIdentifiers:
    @pytest.mark.parametrize("field", ["call_id", "tool_name"])
    def test_is_required(self, model, valid, field):
        payload = {k: v for k, v in valid.items() if k != field}

        with pytest.raises(ValidationError) as exc_info:
            model(**payload)


        assert_single_error(exc_info.value, (field,), "missing")

    @pytest.mark.parametrize("field", ["call_id", "tool_name"])
    @pytest.mark.parametrize(
        ("value", "error_type"),
        [("", "string_too_short"), (None, "string_type"), (123, "string_type")],
    )
    def test_rejects_invalid_value(self, model, valid, field, value, error_type):
        with pytest.raises(ValidationError) as exc_info:
            model(**{**valid, field: value})

        assert_single_error(exc_info.value, (field,), error_type)

    @pytest.mark.parametrize("field", ["call_id", "tool_name"])
    def test_accepts_single_character(self, model, valid, field):
        instance = model(**{**valid, field: "x"})

        assert getattr(instance, field) == "x"

    @pytest.mark.parametrize("field", ["call_id", "tool_name"])
    def test_is_frozen(self, model, valid, field):
        instance = model(**valid)

        with pytest.raises(ValidationError) as exc_info:
            setattr(instance, field, "changed")

        assert_single_error(exc_info.value, (field,), "frozen_instance")
        assert getattr(instance, field) == valid[field]


class TestAgentToolCall:
    def test_arguments_default_to_empty_dict(self):
        assert AgentToolCall(**CALL).arguments == {}

    def test_default_arguments_are_not_shared(self):
        first, second = AgentToolCall(**CALL), AgentToolCall(**CALL)

        first.arguments["query"] = "changed"

        assert second.arguments == {}

    def test_preserves_nested_arguments(self):
        arguments = {"query": "x", "limit": 5, "filters": {"tags": ["a", None]}}

        call = AgentToolCall(**CALL, arguments=arguments)

        assert call.arguments == arguments

    @pytest.mark.parametrize("value", [None, [], "{}, 1"])
    def test_rejects_non_dict_arguments(self, value):
        with pytest.raises(ValidationError) as exc_info:
            AgentToolCall(**CALL, arguments=value)

        assert_single_error(exc_info.value, ("arguments",), "dict_type")


    def test_rejects_non_string_argument_keys(self):
        with pytest.raises(ValidationError) as exc_info:
            AgentToolCall(**CALL, arguments={1: "x"})

            assert exc_info.value.errors()[0]["type"] == "string_type"

    def test_arguments_cannot_be_reassigned(self):
        call = AgentToolCall(**CALL)

        with pytest.raises(ValidationError):
            call.arguments = {"query": "x"}

    def test_json_round_trip(self):
        call = AgentToolCall(**CALL, arguments={"nested": {"n": 1}})

        assert AgentToolCall.model_validate_json(call.model_dump_json()) == call

class TestAgentToolResult:
    def test_optional_fields_default_to_none(self):
        result = AgentToolResult(**RESULT)

        assert result.data is None
        assert result.error is None

    def test_success_is_required(self):
        with pytest.raises(ValidationError) as exc_info:
            AgentToolResult(**CALL)

        assert_single_error(exc_info.value, ("success",), "missing")

    @pytest.mark.parametrize("value", [None, "maybe", 2])
    def test_rejects_invalid_success(self, value):
        with pytest.raises(ValidationError) as exc_info:
            AgentToolResult(**CALL, success=value)

        assert exc_info.value.errors()[0]["loc"] == ("success",)

    def test_successful_result_holds_data(self):
        result = AgentToolResult(**RESULT, data={"items": [1, 2]})

        assert result.success is True
        assert result.data == {"items": [1, 2]}

    def test_failed_result_holds_error(self):
        result = AgentToolResult(**CALL, success=False, error="timed out")

        assert result.success is False
        assert result.error == "timed out"

    @pytest.mark.parametrize(
        ("field", "value", "error_type"),
        [("data", [1], "dict_type"), ("error", 500, "string_type")],
    )

    def test_rejects_invalid_optional_types(self, field, value, error_type):
        with pytest.raises(ValidationError) as exc_info:
            AgentToolResult(**RESULT, **{field: value})

        assert_single_error(exc_info.value, (field,), error_type)

    @pytest.mark.parametrize(
        ("field", "value"),
        [("success", False), ("data", {}), ("error", "changed")],
    )
    def test_is_frozen(self, field, value):
        result = AgentToolResult(**RESULT)

        with pytest.raises(ValidationError) as exc_info:
            setattr(result, field, value)

        assert_single_error(exc_info.value, (field,), "frozen_instance")

    def test_json_round_trip(self):
        result = AgentToolResult(**RESULT, data={"n": 1})

        assert AgentToolResult.model_validate_json(result.model_dump_json()) == result

