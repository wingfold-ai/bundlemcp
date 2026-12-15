from pydantic import BaseModel, ConfigDict, Field

from bundlemcp.domain.servers.tool_approval_policy import ToolApprovalPolicy


class ToolServingSettings(BaseModel):
    """The gateway-wide settings that decide which cached tools are served."""

    model_config = ConfigDict(frozen=True)

    tool_approval_policy: ToolApprovalPolicy = Field(
        default=ToolApprovalPolicy.FLAG,
        description="Policy of every server that does not set its own",
    )
    suspend_unhealthy_servers: bool = Field(
        default=False,
        description="Whether a server whose health is error is kept from clients until it "
        "answers a probe again",
    )
