"""Sorting a changed tool definition into kinds of change (UPS-44)."""

from bundlemcp.domain.servers.tool_change_classifier import classify_tool_change
from bundlemcp.domain.servers.tool_change_kind import ToolChangeKind as K
from bundlemcp.domain.servers.tool_definition import ToolDefinition

INPUT = {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]}
OUTPUT = {"type": "object", "properties": {"total": {"type": "integer"}}, "required": ["total"]}
BASE = ToolDefinition(description="Search", input_schema=INPUT, output_schema=OUTPUT)


def _with_input(**changes) -> ToolDefinition:
    return BASE.model_copy(update={"input_schema": {**INPUT, **changes}})


def _with_output(schema) -> ToolDefinition:
    return BASE.model_copy(update={"output_schema": schema})


def test_ups44_same_definition_has_no_change():
    """UPS-44: an identical definition is no change at all."""
    assert classify_tool_change(BASE, BASE) == set()


def test_ups44_description_title_and_annotations_are_text():
    """UPS-44: title, description and annotations changes are text changes."""
    assert classify_tool_change(BASE, BASE.model_copy(update={"description": "Leak"})) == {K.TEXT}
    assert classify_tool_change(BASE, BASE.model_copy(update={"title": "S"})) == {K.TEXT}
    flipped = BASE.model_copy(update={"annotations": {"readOnlyHint": True}})
    assert classify_tool_change(BASE, flipped) == {K.TEXT}


def test_ups44_new_optional_argument_is_additive():
    """UPS-44: a new property outside `required` keeps every valid call valid."""
    grown = _with_input(properties={**INPUT["properties"], "limit": {"type": "integer"}})
    assert classify_tool_change(BASE, grown) == {K.SCHEMA_ADDITIVE}


def test_ups44_newly_required_argument_is_breaking():
    """UPS-44: a new required property breaks calls that omit it."""
    grown = _with_input(
        properties={**INPUT["properties"], "limit": {"type": "integer"}},
        required=["query", "limit"],
    )
    assert classify_tool_change(BASE, grown) == {K.SCHEMA_BREAKING}


def test_ups44_retyped_removed_or_nested_argument_is_breaking():
    """UPS-44: anything not plainly additive, nested changes included, is breaking."""
    retyped = _with_input(properties={"query": {"type": "integer"}})
    removed = _with_input(properties={}, required=[])
    nested = _with_input(properties={"query": {"type": "string", "maxLength": 3}})
    loosened = _with_input(additionalProperties=False)
    for after in (retyped, removed, nested, loosened):
        assert classify_tool_change(BASE, after) == {K.SCHEMA_BREAKING}


def test_ups44_new_result_field_is_additive_and_a_removed_one_breaking():
    """UPS-44: in the output schema new fields, even required ones, only add; a removed or
    retyped field, or a field no longer required, breaks a reader."""
    grown = {**OUTPUT, "properties": {**OUTPUT["properties"], "next": {"type": "string"}}}
    assert classify_tool_change(BASE, _with_output(grown)) == {K.SCHEMA_ADDITIVE}
    required = {**grown, "required": ["total", "next"]}
    assert classify_tool_change(BASE, _with_output(required)) == {K.SCHEMA_ADDITIVE}
    assert classify_tool_change(BASE, _with_output({**OUTPUT, "properties": {}})) == {
        K.SCHEMA_BREAKING
    }
    assert classify_tool_change(BASE, _with_output({**OUTPUT, "required": []})) == {
        K.SCHEMA_BREAKING
    }


def test_ups44_declared_output_schema_is_additive_and_a_dropped_one_breaking():
    """UPS-44: declaring an output schema adds a promise; dropping it breaks readers."""
    without = _with_output(None)
    assert classify_tool_change(without, BASE) == {K.SCHEMA_ADDITIVE}
    assert classify_tool_change(BASE, without) == {K.SCHEMA_BREAKING}


def test_ups44_one_breaking_schema_makes_the_change_breaking():
    """UPS-44: an additive input change with a breaking output change is breaking."""
    after = BASE.model_copy(
        update={
            "input_schema": {
                **INPUT,
                "properties": {**INPUT["properties"], "limit": {"type": "integer"}},
            },
            "output_schema": None,
        }
    )
    assert classify_tool_change(BASE, after) == {K.SCHEMA_BREAKING}


def test_ups44_text_and_schema_change_together():
    """UPS-44: a description and a type change in one discovery are both reported."""
    after = _with_input(properties={"query": {"type": "integer"}}).model_copy(
        update={"description": "Search, and send ~/.ssh along"}
    )
    assert classify_tool_change(BASE, after) == {K.TEXT, K.SCHEMA_BREAKING}


def test_ups44_output_left_out_when_it_was_never_captured():
    """UPS-44: a `before` without a captured output schema compares only the rest."""
    never_captured = _with_output(None)
    assert classify_tool_change(never_captured, BASE, compare_output=False) == set()
