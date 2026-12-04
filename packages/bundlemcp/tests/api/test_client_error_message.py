"""What a client is told when an upstream request fails, and what the operator keeps."""

import httpx
from bundlemcp.api.mcp.tool_call.call_outcome import UPSTREAM_FAILURE, CallOutcome
from bundlemcp.api.mcp.tool_call.call_status import CallStatus
from bundlemcp.api.mcp.upstream.client_error_message import UPSTREAM_FAILED, client_error_message
from mcp.shared.exceptions import MCPError

INTERNAL = "All connection attempts failed: http://10.0.3.7:9000/mcp"


def test_upstream_jsonrpc_error_is_passed_on():
    """The upstream's own JSON-RPC error message is its answer to the caller."""
    assert client_error_message(MCPError(-32602, "unknown prompt: greet")) == (
        "unknown prompt: greet"
    )


def test_jsonrpc_error_found_in_the_exception_chain():
    try:
        try:
            raise MCPError(-32602, "unknown prompt: greet")
        except MCPError as inner:
            raise RuntimeError("wrapped") from inner
    except RuntimeError as outer:
        assert client_error_message(outer) == "unknown prompt: greet"


def test_jsonrpc_error_found_in_an_exception_group():
    group = ExceptionGroup("task group", [MCPError(-32001, "rate limited upstream")])
    assert client_error_message(group) == "rate limited upstream"


def test_transport_error_text_never_reaches_the_client():
    """A refused connection names an internal address; the client gets a fixed message."""
    message = client_error_message(httpx.ConnectError(INTERNAL))
    assert message == UPSTREAM_FAILED
    assert "10.0.3.7" not in message


def test_gateway_fault_text_never_reaches_the_client():
    assert client_error_message(KeyError("/srv/bundlemcp/secrets.toml")) == UPSTREAM_FAILED


def test_passed_on_message_is_cut_to_the_limit():
    assert client_error_message(MCPError(-32000, "x" * 300), limit=200) == "x" * 200


def test_outcome_sends_the_client_message_and_keeps_the_detail():
    outcome = CallOutcome(
        status=CallStatus.ERROR,
        error_message=UPSTREAM_FAILED,
        detail=INTERNAL,
        code=UPSTREAM_FAILURE,
    )
    assert outcome.body(lambda payload: payload)["error"]["message"] == UPSTREAM_FAILED
    assert outcome.operator_message == INTERNAL


def test_outcome_without_detail_keeps_the_client_message():
    outcome = CallOutcome(status=CallStatus.ERROR, error_message="cancelled")
    assert outcome.operator_message == "cancelled"
