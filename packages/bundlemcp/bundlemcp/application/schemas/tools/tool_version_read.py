import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from bundlemcp.domain.servers.tool_change_kind import ToolChangeKind
from bundlemcp.domain.servers.tool_version import ToolVersion


class ToolVersionRead(BaseModel):
    """One definition a tool has had, as discovery first saw it."""

    id: uuid.UUID = Field(description="Identifier of the version")
    version: int = Field(description="1 for the first definition seen, then counting up")
    title: str | None = Field(description="Display title the upstream reported")
    description: str | None = Field(description="Description the upstream reported")
    input_schema: dict[str, Any] = Field(description="JSON Schema of the arguments")
    output_schema: dict[str, Any] | None = Field(
        description="JSON Schema of the structured result; null when none was declared"
    )
    annotations: dict[str, Any] | None = Field(description="MCP tool annotations")
    changes: list[ToolChangeKind] = Field(
        description="How this definition differs from the version before; empty for the first "
        "version and for one that only recorded an output schema seen for the first time"
    )
    first_seen_at: datetime = Field(description="When discovery first saw this definition")

    @classmethod
    def of(cls, version: ToolVersion) -> ToolVersionRead:
        return cls.model_validate(version, from_attributes=True)
