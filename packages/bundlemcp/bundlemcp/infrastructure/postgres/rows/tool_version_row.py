"""The ``tool_versions`` table, as SQLAlchemy sees it."""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import JSON, Column, ForeignKey, UniqueConstraint
from sqlmodel import Field, SQLModel

from bundlemcp.infrastructure.postgres.utc_datetime import timestamp_column


class ToolVersionRow(SQLModel, table=True):
    __tablename__ = "tool_versions"
    __table_args__ = (UniqueConstraint("tool_id", "version", name="uq_tool_versions_tool_version"),)

    id: uuid.UUID = Field(
        default_factory=uuid.uuid4, primary_key=True, description="Identifier of the version"
    )
    tool_id: uuid.UUID = Field(
        sa_column=Column(ForeignKey("tools.id", ondelete="CASCADE"), index=True),
        description="Cached tool this is a version of",
    )
    version: int = Field(description="1 for the first definition seen, then counting up")
    title: str | None = Field(default=None, description="Display title the upstream reported")
    description: str | None = Field(default=None, description="Description the upstream reported")
    input_schema: dict[str, Any] = Field(
        default_factory=dict, sa_column=Column(JSON), description="JSON Schema of the arguments"
    )
    output_schema: dict[str, Any] | None = Field(
        default=None,
        sa_column=Column(JSON),
        description="JSON Schema of the structured result, when one was declared",
    )
    annotations: dict[str, Any] | None = Field(
        default=None, sa_column=Column(JSON), description="MCP tool annotations, as reported"
    )
    schema_hash: str = Field(description="Hash of this definition")
    changes: list[str] = Field(
        default_factory=list,
        sa_column=Column(JSON, nullable=False),
        description="How this definition differs from the version before",
    )
    first_seen_at: datetime = Field(
        sa_column=timestamp_column(nullable=False),
        description="When discovery first saw this definition",
    )
