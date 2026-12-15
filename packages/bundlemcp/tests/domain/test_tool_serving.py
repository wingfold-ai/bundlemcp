"""Whether a cached tool is served, and why not (UPS-46, UPS-47, UPS-48, UPS-49)."""

from datetime import UTC, datetime

import pytest
from bundlemcp.domain.servers.health_status import HealthStatus
from bundlemcp.domain.servers.mcp_server import McpServer
from bundlemcp.domain.servers.tool import Tool
from bundlemcp.domain.servers.tool_approval_policy import ToolApprovalPolicy
from bundlemcp.domain.servers.tool_change_kind import ToolChangeKind
from bundlemcp.domain.servers.tool_serving import ToolServing
from bundlemcp.domain.servers.tool_serving_settings import ToolServingSettings

NOW = datetime(2026, 12, 15, tzinfo=UTC)
FLAG = ToolApprovalPolicy.FLAG
REQUIRE = ToolApprovalPolicy.REQUIRE_APPROVAL


def _server(policy: ToolApprovalPolicy | None = None, health=HealthStatus.OK) -> McpServer:
    return McpServer(
        name="notes", url="http://notes", tool_approval_policy=policy, health_status=health
    )


def _tool(*, changed=False, stale=False, deactivated=False) -> Tool:
    tool = Tool(server_id=_server().id, name="search", schema_hash="h")
    if changed:
        tool.note_change({ToolChangeKind.TEXT}, NOW)
    if stale:
        tool.stale_since = NOW
    if deactivated:
        tool.deactivated_at = NOW
    return tool


def _settings(default=FLAG, suspend=False) -> ToolServingSettings:
    return ToolServingSettings(tool_approval_policy=default, suspend_unhealthy_servers=suspend)


def test_ups46_policy_of_a_server_is_its_own_or_the_default():
    """UPS-46: a server's own policy wins; None inherits the default."""
    assert ToolApprovalPolicy.effective(None, REQUIRE) == REQUIRE
    assert ToolApprovalPolicy.effective(FLAG, REQUIRE) == FLAG
    assert ToolApprovalPolicy.effective(REQUIRE, FLAG) == REQUIRE


@pytest.mark.parametrize(
    ("server_policy", "default", "expected"),
    [
        (None, FLAG, ToolServing.SERVED),
        (None, REQUIRE, ToolServing.AWAITING_APPROVAL),
        (REQUIRE, FLAG, ToolServing.AWAITING_APPROVAL),
        (FLAG, REQUIRE, ToolServing.SERVED),
    ],
)
def test_ups46_ups47_changed_tool_is_served_only_under_flag(server_policy, default, expected):
    """UPS-46/UPS-47: a changed tool is served under flag and awaits approval otherwise."""
    assert (
        ToolServing.of(_server(server_policy), _tool(changed=True), _settings(default)) == expected
    )


def test_ups47_unchanged_tool_is_served_under_require_approval():
    """UPS-47: only a tool marked changed waits for approval."""
    assert ToolServing.of(_server(REQUIRE), _tool(), _settings()) == ToolServing.SERVED


def test_ups48_deactivated_tool_is_not_served_under_any_policy():
    """UPS-48: a deactivated tool is not served, changed or not, under either policy."""
    for policy in (FLAG, REQUIRE):
        tool = _tool(deactivated=True)
        assert ToolServing.of(_server(policy), tool, _settings()) == ToolServing.DEACTIVATED


def test_ups49_server_in_error_is_suspended_only_when_the_setting_is_on():
    """UPS-49: health error suspends the server's tools only with suspension on."""
    server = _server(health=HealthStatus.ERROR)
    assert ToolServing.of(server, _tool(), _settings()) == ToolServing.SERVED
    assert ToolServing.of(server, _tool(), _settings(suspend=True)) == ToolServing.SERVER_SUSPENDED
    assert ToolServing.suspends(server, _settings(suspend=True))
    assert not ToolServing.suspends(_server(health=HealthStatus.UNKNOWN), _settings(suspend=True))


def test_ups47_reasons_follow_their_precedence():
    """UPS-47: suspended before deactivated before stale before awaiting approval."""
    settings = _settings(REQUIRE, suspend=True)
    every = _tool(changed=True, stale=True, deactivated=True)
    failing = _server(health=HealthStatus.ERROR)
    assert ToolServing.of(failing, every, settings) == ToolServing.SERVER_SUSPENDED
    assert ToolServing.of(_server(), every, settings) == ToolServing.DEACTIVATED
    every.deactivated_at = None
    assert ToolServing.of(_server(), every, settings) == ToolServing.STALE
    every.stale_since = None
    assert ToolServing.of(_server(), every, settings) == ToolServing.AWAITING_APPROVAL
