import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from bundlemcp.domain.servers.tool_change_kind import ToolChangeKind


class Tool(BaseModel):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, description="Identifier of the cached tool")
    server_id: uuid.UUID = Field(
        description="Server that provides the tool",
    )
    name: str = Field(description="Tool name as the upstream server reports it")
    title: str | None = Field(default=None, description="Display title the upstream server reports")
    description: str | None = Field(
        default=None, description="Description the upstream server reports"
    )
    input_schema: dict[str, Any] = Field(
        default_factory=dict,
        description="JSON Schema for the tool's arguments",
    )
    annotations: dict[str, Any] | None = Field(
        default=None,
        description="MCP tool annotations such as read-only and destructive hints",
    )
    output_schema: dict[str, Any] | None = Field(
        default=None,
        description="JSON Schema of the tool's structured result, when the upstream declares one",
    )
    output_schema_captured: bool = Field(
        default=True,
        description="Whether the output schema was captured; false only for a tool cached before "
        "output schemas were, until its next discovery records one without counting a change",
    )
    schema_hash: str = Field(
        description="Hash of the definition, so an unchanged tool costs no write on re-probe"
    )
    stale_since: datetime | None = Field(
        default=None,
        description="When a successful discovery of the server first stopped listing the tool; "
        "None while the server lists it. A stale tool is not served but keeps its curation, "
        "and is served again if the server lists it again",
    )

    deactivated_at: datetime | None = Field(
        default=None,
        description="When an admin took the tool out of service; None while it is active. "
        "Independent of changes: approving one does not activate the tool",
    )
    version: int = Field(
        default=1, ge=1, description="Number of the current definition in the tool's history"
    )
    acknowledged_version: int = Field(
        default=1, ge=1, description="Version an admin last acknowledged as reviewed"
    )
    changed_since: datetime | None = Field(
        default=None,
        description="When the oldest change not yet acknowledged was found; None while the tool "
        "has no unacknowledged change",
    )
    pending_changes: list[ToolChangeKind] = Field(
        default_factory=list,
        description="Every kind of change found since the last acknowledgement, each once",
    )

    @property
    def is_changed(self) -> bool:
        """Discovery found a change that no admin has acknowledged yet."""
        return self.changed_since is not None

    def note_change(self, changes: set[ToolChangeKind], now: datetime) -> None:
        """Mark the tool changed, keeping the time of its oldest unacknowledged change."""
        if self.changed_since is None:
            self.changed_since = now
        self.pending_changes = sorted(set(self.pending_changes) | changes)

    def acknowledge(self) -> None:
        """Record the current definition as reviewed."""
        self.acknowledged_version = self.version
        self.changed_since = None
        self.pending_changes = []

    @property
    def is_deactivated(self) -> bool:
        """An admin took the tool out of service."""
        return self.deactivated_at is not None

    @property
    def is_stale(self) -> bool:
        """The latest successful discovery of the server did not list this tool."""
        return self.stale_since is not None
