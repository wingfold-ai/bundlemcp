"""The ``audit_records`` table, as SQLAlchemy sees it."""

import uuid
from datetime import datetime

from sqlalchemy import Column, ForeignKey, Index, String, text
from sqlmodel import Field, SQLModel

from bundlemcp.domain.audit.audit_kind import AuditKind
from bundlemcp.domain.audit.audit_status import AuditStatus
from bundlemcp.domain.endpoints.endpoint_auth_mode import EndpointAuthMode
from bundlemcp.domain.shared.clock import utcnow
from bundlemcp.infrastructure.postgres.utc_datetime import timestamp_column


class AuditRecordRow(SQLModel, table=True):
    __tablename__ = "audit_records"
    __table_args__ = (
        Index("ix_audit_created_endpoint", "created_at", "endpoint_name"),
        Index("ix_audit_status", "status"),
        Index("ix_audit_idempotency_key", "idempotency_key"),
        Index("ix_audit_target_user_id", "target_user_id"),
    )

    id: uuid.UUID = Field(
        default_factory=uuid.uuid4, primary_key=True, description="Identifier of the record"
    )
    created_at: datetime = Field(
        default_factory=utcnow,
        sa_column=timestamp_column(index=True),
        description="When the call or action was recorded",
    )
    kind: AuditKind = Field(
        default=AuditKind.TOOL_CALL,
        sa_column=Column(String, nullable=False, server_default=text("'tool_call'")),
        description="What the record is about: a tool call, a management action, or a change "
        "discovery found in a tool",
    )
    action: str | None = Field(
        default=None,
        description="What a management record says happened; null on a tool-call record",
    )
    endpoint_id: uuid.UUID | None = Field(
        default=None,
        sa_column=Column(ForeignKey("endpoints.id", ondelete="SET NULL"), nullable=True),
        description="Endpoint the call arrived on; cleared if that endpoint is later deleted",
    )
    endpoint_name: str = Field(
        description="Endpoint name as it was at the time, kept so the record survives a delete; "
        "empty on a management record"
    )
    bundle_name: str = Field(
        description="Bundle the endpoint exposed at the time of the call; empty on a management "
        "record"
    )
    server_name: str | None = Field(
        default=None,
        description="Upstream server the call was routed to; null if it never got that far",
    )
    tool_name: str | None = Field(
        default=None, description="Tool name as the upstream server knows it"
    )
    tool_version: int | None = Field(
        default=None,
        description="Version of the tool definition a tool-change record is about; null otherwise",
    )
    presented_tool_name: str | None = Field(
        default=None,
        description="Tool name as the client used it, after prefixing, overrides and the profile",
    )
    user_id: uuid.UUID | None = Field(
        default=None,
        sa_column=Column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        description="Authenticated user, when OAuth was used",
    )
    api_key_id: uuid.UUID | None = Field(
        default=None,
        sa_column=Column(ForeignKey("api_keys.id", ondelete="SET NULL"), nullable=True),
        description="API key used, when one was",
    )
    target_user_id: uuid.UUID | None = Field(
        default=None,
        # no foreign key: the column names a user that may since have been deleted
        description="User a management action acted on, such as the user a deletion removed; kept "
        "after that user is gone. Null on every other record",
    )
    auth_method: EndpointAuthMode | None = Field(
        default=None,
        sa_type=String,
        description="How the caller authenticated: oauth, api_key or none",
    )
    session_id: str | None = Field(default=None, description="MCP session the call belonged to")
    idempotency_key: str | None = Field(
        default=None,
        description="Metering idempotency key of the invocation this leg belongs to, the same "
        "on all its legs; null for a call denied before metering, such as an unknown tool",
    )
    status: AuditStatus = Field(
        sa_type=String, description="Outcome of the call: success, error or denied"
    )
    denied_reason: str | None = Field(
        default=None,
        description="Why a denied call was refused, such as a metering or rate-limit decision",
    )
    duration_ms: int | None = Field(
        default=None,
        description="Time spent on the upstream call; null when the call was denied",
    )
    error_message: str | None = Field(
        default=None, description="Failure detail when the call errored, truncated if long"
    )
