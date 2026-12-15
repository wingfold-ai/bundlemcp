import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from bundlemcp.domain.servers.tool_change_kind import ToolChangeKind
from bundlemcp.domain.servers.tool_serving import ToolServing


class BundleToolRead(BaseModel):
    """A member server's tool with this bundle's curation applied."""

    tool_id: uuid.UUID = Field(description="Identifier of the cached upstream tool")
    server_name: str = Field(description="Server that provides the tool")
    name: str = Field(description="Tool name as the upstream server reports it")
    title: str | None = Field(description="Upstream display title, before any override")
    description: str | None = Field(description="Upstream description, before any override")
    member_enabled: bool = Field(
        description="Whether the owning server's membership is enabled; a disabled member "
        "hides its tools regardless of their own toggle"
    )
    enabled: bool = Field(
        description="Whether this tool is served through the bundle; true unless curated off"
    )
    presented_name: str = Field(
        description="Name clients see: the override if set, otherwise 'server__tool'"
    )
    override_name: str | None = Field(description="Replacement name set on this bundle")
    override_title: str | None = Field(description="Replacement title set on this bundle")
    override_description: str | None = Field(
        description="Replacement description set on this bundle"
    )
    override_annotations: dict[str, Any] | None = Field(
        description="Replacement MCP annotations set on this bundle, such as read-only and "
        "destructive hints"
    )
    stale: bool = Field(
        description="True when the latest successful discovery of the owning server no longer "
        "listed the tool. A stale tool is not served but keeps this curation, and is served "
        "with it again if the server lists it again"
    )
    serving: ToolServing = Field(
        description="Whether the owning server's tool is served at all, before this bundle's "
        "curation, and if not, why: served, server_suspended, deactivated, stale or "
        "awaiting_approval"
    )
    changed: bool = Field(
        description="True while discovery has found a change to the upstream tool that no admin "
        "has acknowledged; acknowledged on the owning server's tool, for every bundle at once"
    )
    changed_since: datetime | None = Field(
        description="When the oldest unacknowledged change was found; null when not changed"
    )
    pending_changes: list[ToolChangeKind] = Field(
        description="Every kind of change found since the last acknowledgement"
    )
    acknowledged_version: int = Field(
        description="Version of the upstream definition an admin last acknowledged; the "
        "server's tool history holds it and the newer ones"
    )
