import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from bundlemcp.domain.audit.audit_kind import AuditKind
from bundlemcp.domain.audit.audit_status import AuditStatus
from bundlemcp.domain.endpoints.endpoint_auth_mode import EndpointAuthMode
from bundlemcp.domain.shared.clock import utcnow


class AuditRecord(BaseModel):
    """Append-only record of a tool call, a management action or a tool change.

    Nullable foreign keys and denormalized names let a record outlive the endpoint, user or
    key it names. A management record names no endpoint, bundle or tool; its ``action`` says
    what happened. A tool-change record names the server, the tool and its version, and no
    caller: discovery found the change.
    """

    id: uuid.UUID = Field(default_factory=uuid.uuid4, description="Identifier of the record")
    created_at: datetime = Field(
        default_factory=utcnow,
        description="When the call or action was recorded",
    )
    kind: AuditKind = Field(
        default=AuditKind.TOOL_CALL,
        description="What the record is about: a tool call, a management action, or a change "
        "discovery found in a tool",
    )
    action: str | None = Field(
        default=None,
        description="What a management record says happened, such as "
        "'export.secrets_included'; null on a tool-call record",
    )
    endpoint_id: uuid.UUID | None = Field(
        default=None,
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
        description="Authenticated user, when OAuth was used",
    )
    api_key_id: uuid.UUID | None = Field(
        default=None,
        description="API key used, when one was",
    )
    auth_method: EndpointAuthMode | None = Field(
        default=None,
        description="How the caller authenticated: oauth, api_key or none",
    )
    target_user_id: uuid.UUID | None = Field(
        default=None,
        description="User a management action acted on, such as the user a deletion removed; kept "
        "after that user is gone. Null on every other record",
    )
    session_id: str | None = Field(default=None, description="MCP session the call belonged to")
    idempotency_key: str | None = Field(
        default=None,
        description="Metering idempotency key of the invocation this leg belongs to, the same "
        "on all its legs; null for a call denied before metering, such as an unknown tool",
    )
    status: AuditStatus = Field(description="Outcome of the call: success, error or denied")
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

    @classmethod
    def management_event(
        cls,
        action: str,
        *,
        user_id: uuid.UUID | None,
        api_key_id: uuid.UUID | None,
        auth_method: EndpointAuthMode | None,
        target_user_id: uuid.UUID | None = None,
    ) -> AuditRecord:
        """A successful management action by the given user or key; it names no endpoint or tool.

        Only the action's name is kept, never a value the action handled, and the id of the
        user it acted on when it acted on one.
        """
        return cls(
            kind=AuditKind.MANAGEMENT,
            action=action,
            endpoint_name="",
            bundle_name="",
            user_id=user_id,
            api_key_id=api_key_id,
            auth_method=auth_method,
            target_user_id=target_user_id,
            status=AuditStatus.SUCCESS,
        )

    @classmethod
    def tool_change(
        cls, server_name: str, tool_name: str, *, version: int, changes: list[str]
    ) -> AuditRecord:
        """Discovery found this change in a tool; ``action`` names its kinds, joined by '+'.

        Only names and kinds are kept, never the definition text.
        """
        return cls(
            kind=AuditKind.TOOL_CHANGE,
            action="+".join(changes),
            endpoint_name="",
            bundle_name="",
            server_name=server_name,
            tool_name=tool_name,
            tool_version=version,
            status=AuditStatus.SUCCESS,
        )
