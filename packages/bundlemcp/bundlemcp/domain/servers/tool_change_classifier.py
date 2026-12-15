"""Sorting a changed tool definition into the kinds of change an admin reviews."""

from typing import Any

from bundlemcp.domain.servers.tool_change_kind import ToolChangeKind
from bundlemcp.domain.servers.tool_definition import ToolDefinition


def _properties(schema: dict[str, Any]) -> dict[str, Any]:
    properties = schema.get("properties", {})
    return properties if isinstance(properties, dict) else {}


def _required(schema: dict[str, Any]) -> set[str]:
    required = schema.get("required", [])
    return (
        {name for name in required if isinstance(name, str)}
        if isinstance(required, list)
        else set()
    )


def _rest(schema: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in schema.items() if key not in ("properties", "required")}


def _only_grown(before: dict[str, Any], after: dict[str, Any]) -> bool:
    """``after`` keeps every top-level property of ``before`` unchanged and adds some."""
    old, new = _properties(before), _properties(after)
    return _rest(before) == _rest(after) and all(
        name in new and new[name] == value for name, value in old.items()
    )


def _input_is_additive(before: dict[str, Any], after: dict[str, Any]) -> bool:
    """Every call that was valid stays valid: only new arguments, none of them required."""
    return _only_grown(before, after) and _required(after) == _required(before)


def _output_is_additive(before: dict[str, Any] | None, after: dict[str, Any] | None) -> bool:
    """Every reader of the old result still finds what it read: only new fields."""
    if before is None:
        return True  # a newly declared output schema only adds a promise
    if after is None:
        return False
    return _only_grown(before, after) and _required(after) >= _required(before)


def classify_tool_change(
    before: ToolDefinition, after: ToolDefinition, *, compare_output: bool = True
) -> set[ToolChangeKind]:
    """The kinds of change from ``before`` to ``after``; empty when they are the same.

    A schema change counts as additive only when it is plainly so at the top level; anything
    the comparison cannot show to be additive, nested changes included, is breaking. With
    ``compare_output`` off, the output schema is left out, for a ``before`` whose output schema
    was never captured.
    """
    changes: set[ToolChangeKind] = set()
    if (before.title, before.description, before.annotations) != (
        after.title,
        after.description,
        after.annotations,
    ):
        changes.add(ToolChangeKind.TEXT)
    schema_changes: list[bool] = []
    if before.input_schema != after.input_schema:
        schema_changes.append(_input_is_additive(before.input_schema, after.input_schema))
    if compare_output and before.output_schema != after.output_schema:
        schema_changes.append(_output_is_additive(before.output_schema, after.output_schema))
    if schema_changes:
        changes.add(
            ToolChangeKind.SCHEMA_ADDITIVE
            if all(schema_changes)
            else ToolChangeKind.SCHEMA_BREAKING
        )
    return changes
