import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from bundlemcp.domain.servers.tool_change_kind import ToolChangeKind

# the newest versions of a tool kept; older ones are dropped as new ones arrive
KEPT_TOOL_VERSIONS = 50


class ToolVersion(BaseModel):
    """One definition a cached tool has had, kept after the cache moved on."""

    id: uuid.UUID = Field(default_factory=uuid.uuid4, description="Identifier of the version")
    tool_id: uuid.UUID = Field(description="Cached tool this is a version of")
    version: int = Field(ge=1, description="1 for the first definition seen, then counting up")
    title: str | None = Field(default=None, description="Display title the upstream reported")
    description: str | None = Field(default=None, description="Description the upstream reported")
    input_schema: dict[str, Any] = Field(
        default_factory=dict, description="JSON Schema of the arguments, as reported"
    )
    output_schema: dict[str, Any] | None = Field(
        default=None, description="JSON Schema of the structured result, when one was declared"
    )
    annotations: dict[str, Any] | None = Field(
        default=None, description="MCP tool annotations, as reported"
    )
    schema_hash: str = Field(description="Hash of this definition")
    changes: list[ToolChangeKind] = Field(
        default_factory=list,
        description="How this definition differs from the version before; empty for the first "
        "version and for one that only recorded an output schema captured for the first time",
    )
    first_seen_at: datetime = Field(description="When discovery first saw this definition")
