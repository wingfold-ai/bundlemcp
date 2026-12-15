from enum import StrEnum

from bundlemcp.domain.servers.health_status import HealthStatus
from bundlemcp.domain.servers.mcp_server import McpServer
from bundlemcp.domain.servers.tool import Tool
from bundlemcp.domain.servers.tool_approval_policy import ToolApprovalPolicy
from bundlemcp.domain.servers.tool_serving_settings import ToolServingSettings


class ToolServing(StrEnum):
    """Whether a cached tool is served to clients and, if not, why."""

    SERVED = "served"
    # the server's health is error and failing servers are suspended
    SERVER_SUSPENDED = "server_suspended"
    # an admin took the tool out of service
    DEACTIVATED = "deactivated"
    # the server's latest successful discovery no longer lists the tool
    STALE = "stale"
    # the tool has an unapproved change and its server requires approval
    AWAITING_APPROVAL = "awaiting_approval"

    @classmethod
    def of(cls, server: McpServer, tool: Tool, settings: ToolServingSettings) -> ToolServing:
        """The one answer serving, the tool reads and the curation read all give.

        When several reasons apply, the one an admin can act on least directly
        comes first: the server's health, then a deactivation, then the
        upstream no longer listing the tool, then a pending approval.
        """
        if cls.suspends(server, settings):
            return cls.SERVER_SUSPENDED
        if tool.is_deactivated:
            return cls.DEACTIVATED
        if tool.is_stale:
            return cls.STALE
        policy = ToolApprovalPolicy.effective(
            server.tool_approval_policy, settings.tool_approval_policy
        )
        if tool.is_changed and policy == ToolApprovalPolicy.REQUIRE_APPROVAL:
            return cls.AWAITING_APPROVAL
        return cls.SERVED

    @staticmethod
    def suspends(server: McpServer, settings: ToolServingSettings) -> bool:
        """Whether the server is kept from clients altogether: prompts and resources too."""
        return settings.suspend_unhealthy_servers and server.health_status == HealthStatus.ERROR
