"""The ``tools`` table, as SQLAlchemy sees it."""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import JSON, Boolean, Column, ForeignKey, Integer, UniqueConstraint, text
from sqlmodel import Field, SQLModel

from bundlemcp.infrastructure.postgres.utc_datetime import timestamp_column


class ToolRow(SQLModel, table=True):
    __tablename__ = "tools"
    __table_args__ = (UniqueConstraint("server_id", "name", name="uq_tools_server_name"),)

    id: uuid.UUID = Field(
        default_factory=uuid.uuid4, primary_key=True, description="Identifier of the cached tool"
    )
    server_id: uuid.UUID = Field(
        sa_column=Column(ForeignKey("mcp_servers.id", ondelete="CASCADE"), index=True),
        description="Server that provides the tool",
    )
    name: str = Field(description="Tool name as the upstream server reports it")
    title: str | None = Field(default=None, description="Display title the upstream server reports")
    description: str | None = Field(
        default=None, description="Description the upstream server reports"
    )
    input_schema: dict[str, Any] = Field(
        default_factory=dict,
        sa_column=Column(JSON),
        description="JSON Schema for the tool's arguments",
    )
    annotations: dict[str, Any] | None = Field(
        default=None,
        sa_column=Column(JSON),
        description="MCP tool annotations such as read-only and destructive hints",
    )
    output_schema: dict[str, Any] | None = Field(
        default=None,
        sa_column=Column(JSON),
        description="JSON Schema of the tool's structured result, when the upstream declares one",
    )
    output_schema_captured: bool = Field(
        default=True,
        sa_column=Column(Boolean, nullable=False, server_default=text("true")),
        description="Whether the output schema was captured; false for a tool cached before "
        "output schemas were, until its next discovery",
    )
    schema_hash: str = Field(
        description="Hash of the definition, so an unchanged tool costs no write on re-probe"
    )
    stale_since: datetime | None = Field(
        default=None,
        sa_column=timestamp_column(nullable=True),
        description="When a successful discovery of the server first stopped listing the tool; "
        "None while the server lists it. A stale tool is not served but keeps its curation, "
        "and is served again if the server lists it again",
    )
    deactivated_at: datetime | None = Field(
        default=None,
        sa_column=timestamp_column(nullable=True),
        description="When an admin took the tool out of service; None while it is active",
    )
    version: int = Field(
        default=1,
        sa_column=Column(Integer, nullable=False, server_default=text("1")),
        description="Number of the current definition in the tool's history",
    )
    acknowledged_version: int = Field(
        default=1,
        sa_column=Column(Integer, nullable=False, server_default=text("1")),
        description="Version an admin last acknowledged as reviewed",
    )
    changed_since: datetime | None = Field(
        default=None,
        sa_column=timestamp_column(nullable=True),
        description="When the oldest unacknowledged change was found; None without one",
    )
    pending_changes: list[str] = Field(
        default_factory=list,
        sa_column=Column(JSON, nullable=False, server_default=text("'[]'")),
        description="Kinds of change found since the last acknowledgement",
    )
