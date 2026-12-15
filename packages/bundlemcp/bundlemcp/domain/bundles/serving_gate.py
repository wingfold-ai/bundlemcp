from pydantic import BaseModel, ConfigDict, Field

from bundlemcp.domain.bundles.bundle_tool import BundleTool
from bundlemcp.domain.bundles.presented_tool import PresentedTool
from bundlemcp.domain.servers.tool_serving import ToolServing
from bundlemcp.domain.servers.tool_serving_settings import ToolServingSettings


class ServingGate(BaseModel):
    """Drops every tool that is not served: suspended, deactivated, stale or awaiting approval.

    A dropped tool keeps its curation, and is served with it again once the
    reason goes away.
    """

    model_config = ConfigDict(frozen=True)

    settings: ToolServingSettings = Field(description="The gateway-wide serving settings in effect")

    def apply(self, tool: PresentedTool, curation: BundleTool | None) -> PresentedTool | None:
        if ToolServing.of(tool.server, tool.tool, self.settings) != ToolServing.SERVED:
            return None
        return tool
