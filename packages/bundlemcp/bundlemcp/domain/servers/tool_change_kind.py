from enum import StrEnum


class ToolChangeKind(StrEnum):
    """What kind of change discovery found in a cached tool."""

    # the title, description or annotations differ: the text a model reads before calling
    TEXT = "text"
    # only new optional arguments, or only new result fields; existing callers keep working
    SCHEMA_ADDITIVE = "schema_additive"
    # any other change to the input or output schema
    SCHEMA_BREAKING = "schema_breaking"
    # the server no longer lists the tool
    REMOVED = "removed"
    # the server lists a tool again that it had stopped listing
    REAPPEARED = "reappeared"
    # the server lists a tool for the first time, after its first discovery
    ADDED = "added"
