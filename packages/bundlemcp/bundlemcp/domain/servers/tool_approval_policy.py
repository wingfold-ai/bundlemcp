from enum import StrEnum


class ToolApprovalPolicy(StrEnum):
    """What clients are served while a tool has a change no admin has approved yet."""

    # the newest definition is served at once; the tool is only marked changed
    FLAG = "flag"
    # the tool is neither listed nor callable until an admin approves it
    REQUIRE_APPROVAL = "require_approval"

    @staticmethod
    def effective(
        server_value: ToolApprovalPolicy | None, default: ToolApprovalPolicy
    ) -> ToolApprovalPolicy:
        """The server's own policy when it sets one, else the gateway-wide default."""
        return server_value if server_value is not None else default
