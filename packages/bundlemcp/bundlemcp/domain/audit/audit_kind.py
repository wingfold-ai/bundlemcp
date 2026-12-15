from enum import StrEnum


class AuditKind(StrEnum):
    """What an audit record is about: a tool call, a management action, or a changed tool."""

    TOOL_CALL = "tool_call"
    MANAGEMENT = "management"
    # discovery found a tool whose definition changed, or that vanished or came back
    TOOL_CHANGE = "tool_change"
