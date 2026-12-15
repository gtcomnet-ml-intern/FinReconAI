from uuid import UUID, uuid4

import pytest
from pydantic import ValidationError

from app.modules.agent.domain.context import AgentExecutionContext, AgentExecutionPolicy


def assert_single_error(exc: ValidationError, loc: tuple, error_type: str) -> None:
    errors = exc.errors()
    assert len(errors) == 1
    assert errors[0]["loc"] == loc
    assert errors[0]["type"] == error_type


class TestAgentExecutionPolicy:
    def test_defaults(self):
        assert AgentExecutionPolicy().model_dump() == {
            "max_tool_calls": 5,
            "max_iterations": 6,
            "timeout_seconds": 30.0,
            "max_tool_output_chars": 20_000,
        }

    @pytest.mark.parametrize(
        ("field", "value"),
        [
            ("max_tool_calls", 1),
            ("max_tool_calls", 20),
            ("max_iterations", 1),
            ("max_iterations", 20),
            ("timeout_seconds", 0.001),
            ("timeout_seconds", 120.0),
            ("max_tool_output_chars", 100),
            ("max_tool_output_chars", 1_000_000),
        ],
    )
    def test_accepts_boundary_values(self, field, value):
        policy = AgentExecutionPolicy(**{field: value})

        assert getattr(policy, field) == value

    @pytest.mark.parametrize(
        ("field", "value", "error_type"),
        [
            ("max_tool_calls", 0, "greater_than_equal"),
            ("max_tool_calls", 21, "less_than_equal"),
            ("max_iterations", 0, "greater_than_equal"),
            ("max_iterations", 21, "less_than_equal"),
            ("timeout_seconds", 0, "greater_than"),
            ("timeout_seconds", -1, "greater_than"),
            ("timeout_seconds", 120.001, "less_than_equal"),
            ("timeout_seconds", float("inf"), "less_than_equal"),
            ("timeout_seconds", float("nan"), "less_than_equal"),
            ("max_tool_output_chars", 99, "greater_than_equal"),
        ],
    )

    def test_rejects_out_of_range_values(self, field, value, error_type):
        with pytest.raises(ValidationError) as exc_info:
            AgentExecutionPolicy(**{field: value})

        assert_single_error(exc_info.value, (field,), error_type)

    @pytest.mark.parametrize(
        "field",
        [
            "max_tool_calls",
            "max_iterations",
            "timeout_seconds",
            "max_tool_output_chars",
        ],
    )   
    @pytest.mark.parametrize("value", [None, "not-a-number"])
    def test_rejects_invalid_types(self, field, value):
        with pytest.raises(ValidationError) as exc_info:
            AgentExecutionPolicy(**{field: value})

        assert exc_info.value.errors()[0]["loc"] == (field,)

    def test_rejects_fractional_integer(self):
        with pytest.raises(ValidationError) as exc_info:
            AgentExecutionPolicy(max_tool_calls=2.5)

        assert_single_error(exc_info.value, ("max_tool_calls",), "int_from_float")

    @pytest.mark.parametrize(
        "field",
        [
            "max_tool_calls",
            "max_iterations",
            "timeout_seconds",
            "max_tool_output_chars",
        ],
    )
    def test_is_frozen(self, field):
        policy = AgentExecutionPolicy()
        original = getattr(policy, field)

        with pytest.raises(ValidationError) as exc_info:
            setattr(policy, field, 10)

        assert_single_error(exc_info.value, (field,), "frozen_instance")
        assert getattr(policy, field) == original

class TestAgentExecutionContext:
    def test_defaults(self):
        account_id = uuid4()

        context = AgentExecutionContext(account_id=account_id)

        assert context.account_id == account_id
        assert isinstance(context.request_id, UUID)
        assert context.request_id.version == 4
        assert context.timezone == "UTC"
        assert context.policy == AgentExecutionPolicy()


    def test_requires_account_id(self):
        with pytest.raises(ValidationError) as exc_info:
            AgentExecutionContext()

        assert_single_error(exc_info.value, ("account_id",), "missing")

    @pytest.mark.parametrize("value", [None, "", "not-a-uuid", 123])
    def test_rejects_invalid_account_id(self, value):
        with pytest.raises(ValidationError) as exc_info:
            AgentExecutionContext(account_id=value)

        assert exc_info.value.errors()[0]["loc"] == ("account_id",)

    def test_parses_uuid_strings(self):
        account_id, request_id = uuid4(), uuid4()

        context = AgentExecutionContext(
            account_id=str(account_id), request_id=str(request_id)
        )

        assert context.account_id == account_id
        assert context.request_id == request_id

    def test_generates_unique_request_ids(self):
        account_id = uuid4()

        first = AgentExecutionContext(account_id=account_id)
        second = AgentExecutionContext(account_id=account_id)

        assert first.request_id != second.request_id

    def test_accepts_explicit_values(self):
        request_id = uuid4()
        policy = AgentExecutionPolicy(max_tool_calls=2)

        context = AgentExecutionContext(
            account_id=uuid4(),
            request_id=request_id,
            timezone="Africa/Lagos",
            policy=policy,
        )

        assert context.request_id == request_id
        assert context.timezone == "Africa/Lagos"
        assert context.policy == policy


    def test_builds_policy_from_dict(self):
        context = AgentExecutionContext(
            account_id=uuid4(), policy={"max_iterations": 3}
        )

        assert context.policy == AgentExecutionPolicy(max_iterations=3)

    def test_validates_nested_policy(self):
        with pytest.raises(ValidationError) as exc_info:
            AgentExecutionContext(account_id=uuid4(), policy={"max_iterations": 99})

        assert_single_error(
            exc_info.value, ("policy", "max_iterations"), "less_than_equal"
        )

    @pytest.mark.parametrize(
        ("field", "value"),
        [
            ("account_id", uuid4()),
            ("request_id", uuid4()),
            ("timezone", "Africa/Lagos"),
            ("policy", AgentExecutionPolicy(max_tool_calls=20)),
        ],
    )
    def test_is_frozen(self, field, value):
        context = AgentExecutionContext(account_id=uuid4())
        original = getattr(context, field)

        with pytest.raises(ValidationError) as exc_info:
            setattr(context, field, value)

        assert_single_error(exc_info.value, (field,), "frozen_instance")
        assert getattr(context, field) == original

    def test_nested_policy_is_frozen(self):
        context = AgentExecutionContext(account_id=uuid4())

        with pytest.raises(ValidationError):
            context.policy.max_tool_calls = 20
