import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from bundlemcp.domain.servers.mcp_server import McpServer
from bundlemcp.domain.servers.tool import Tool
from bundlemcp.domain.servers.tool_change_kind import ToolChangeKind
from bundlemcp.domain.servers.tool_serving import ToolServing
from bundlemcp.domain.servers.tool_serving_settings import ToolServingSettings


class ToolRead(BaseModel):
    """A tool definition as cached from its upstream server."""

    id: uuid.UUID = Field(description="Identifier of the cached tool")
    server_id: uuid.UUID = Field(description="Server that provides the tool")
    server_name: str = Field(description="Name of the server that provides the tool")
    name: str = Field(description="Tool name as the upstream server reports it")
    title: str | None = Field(description="Display title the upstream server reports")
    description: str | None = Field(description="Description the upstream server reports")
    input_schema: dict[str, Any] = Field(description="JSON Schema for the tool's arguments")
    output_schema: dict[str, Any] | None = Field(
        description="JSON Schema of the tool's structured result; null when the upstream "
        "declares none"
    )
    annotations: dict[str, Any] | None = Field(
        description="MCP tool annotations such as read-only and destructive hints"
    )
    version: int = Field(
        description="Number of the current definition; the history lists every kept version"
    )
    acknowledged_version: int = Field(description="Version an admin last acknowledged as reviewed")
    changed: bool = Field(
        description="True while discovery has found a change to the tool that no admin has "
        "acknowledged. Under the 'flag' approval policy clients are served the newest "
        "definition; under 'require_approval' the tool is not served until it is acknowledged"
    )
    changed_since: datetime | None = Field(
        description="When the oldest unacknowledged change was found; null when not changed"
    )
    pending_changes: list[ToolChangeKind] = Field(
        description="Every kind of change found since the last acknowledgement: text (title, "
        "description or annotations), schema_additive, schema_breaking, removed, reappeared or "
        "added (first listed after the server's first discovery)"
    )
    deactivated_at: datetime | None = Field(
        description="When an admin deactivated the tool; null while it is active. A "
        "deactivated tool is served by no endpoint until it is activated again"
    )
    serving: ToolServing = Field(
        description="Whether clients are served the tool and, if not, why: served, "
        "server_suspended (its server is in error and failing servers are suspended), "
        "deactivated, stale, or awaiting_approval (changed under the 'require_approval' policy)"
    )
    stale: bool = Field(
        description="True when the latest successful discovery of the server no longer listed "
        "the tool. A stale tool is not served by any endpoint but keeps its curation; it is "
        "served again if the server lists it again, and a refresh with prune deletes it"
    )
    last_seen_at: datetime | None = Field(
        description="When a successful discovery last listed the tool; for a stale tool, when "
        "a discovery first found it missing. Absent only for a server with no recorded "
        "successful discovery"
    )

    @classmethod
    def of(cls, tool: Tool, server: McpServer, serving: ToolServingSettings) -> ToolRead:
        return cls(
            id=tool.id,
            server_id=tool.server_id,
            server_name=server.name,
            name=tool.name,
            title=tool.title,
            description=tool.description,
            input_schema=tool.input_schema,
            output_schema=tool.output_schema,
            annotations=tool.annotations,
            version=tool.version,
            acknowledged_version=tool.acknowledged_version,
            changed=tool.is_changed,
            changed_since=tool.changed_since,
            pending_changes=tool.pending_changes,
            deactivated_at=tool.deactivated_at,
            serving=ToolServing.of(server, tool, serving),
            stale=tool.is_stale,
            last_seen_at=tool.stale_since if tool.is_stale else server.last_discovered_at,
        )
