from collections.abc import Callable
from typing import Any

from pydantic import BaseModel, Field

from bundlemcp.api.mcp.tool_call.call_status import CallStatus
from bundlemcp.application.metering.meter_outcome import MeterOutcome
from bundlemcp.domain.servers.upstream_reach import UpstreamReach

UPSTREAM_FAILURE = -32000
CANCELLED = -32800


class CallOutcome(BaseModel):
    """What a proxied tools/call produced, before it is rendered as JSON-RPC."""

    status: CallStatus = Field(description="How the call ended")
    result: Any = Field(
        default=None, description="The upstream CallToolResult when the call succeeded"
    )
    input_required: Any = Field(
        default=None,
        description="The upstream's InputRequiredResult when it asked for client input itself",
    )
    error_message: str | None = Field(
        default=None,
        description="Failure text the client receives when the call did not succeed",
    )
    detail: str | None = Field(
        default=None,
        description=(
            "Fuller failure text for the audit log and the upstream's health, never sent to the"
            " client; falls back to error_message when unset"
        ),
    )
    code: int | None = Field(default=None, description="JSON-RPC error code to report, if any")
    failure_reach: UpstreamReach = Field(
        default=UpstreamReach.UNDECIDED,
        description="For a call that raised, whether it got as far as the upstream",
    )

    @property
    def reached_upstream(self) -> bool:
        """The upstream answered, even if with an error result or a request for input."""
        return self.result is not None or self.input_required is not None

    @property
    def upstream_reach(self) -> UpstreamReach:
        """What this call tells about the upstream's health."""
        if self.reached_upstream:
            return UpstreamReach.ANSWERED  # any MCP answer, a tool error included
        return self.failure_reach

    @property
    def operator_message(self) -> str | None:
        """The failure text the audit log and health record keep."""
        return self.detail or self.error_message

    @property
    def meter_outcome(self) -> MeterOutcome:
        """How the metering hook is told this call ended."""
        # the hook, not the gateway, decides what an error result costs
        if self.result is not None and self.status is CallStatus.ERROR:
            return MeterOutcome.TOOL_ERROR  # the tool ran and reported isError
        if self.result is not None:
            return MeterOutcome.RESULT
        if self.code == CANCELLED:
            return MeterOutcome.CANCELLED
        return MeterOutcome.NO_RESULT

    def body(self, shape: Callable[[dict[str, Any]], dict[str, Any]]) -> dict[str, Any]:
        """The result or error member of the client's message, shaped for its revision."""
        if self.result is not None:
            payload = self.result.model_dump(by_alias=True, mode="json", exclude_none=True)
            return {"result": shape(payload)}
        return {
            "error": {
                "code": self.code or UPSTREAM_FAILURE,
                "message": self.error_message or "call failed",
            }
        }

    def jsonrpc(
        self, rpc_id: Any, shape: Callable[[dict[str, Any]], dict[str, Any]]
    ) -> dict[str, Any]:
        """The message the client receives for this outcome, shaped for its revision."""
        return {"jsonrpc": "2.0", "id": rpc_id, **self.body(shape)}
