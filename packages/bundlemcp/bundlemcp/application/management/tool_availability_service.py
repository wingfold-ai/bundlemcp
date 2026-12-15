import uuid

from bundlemcp.application.contracts.persistence.unit_of_work import UnitOfWork
from bundlemcp.application.errors import NotFoundError
from bundlemcp.application.schemas import ToolRead
from bundlemcp.application.serving.bundle_invalidation import invalidate_server_bundles
from bundlemcp.domain.access.principal import Principal
from bundlemcp.domain.audit.audit_record import AuditRecord
from bundlemcp.domain.servers.mcp_server import McpServer
from bundlemcp.domain.servers.tool import Tool
from bundlemcp.domain.servers.tool_serving_settings import ToolServingSettings
from bundlemcp.domain.shared.clock import utcnow

TOOL_DEACTIVATED = "tool.deactivated"
TOOL_ACTIVATED = "tool.activated"


class ToolAvailabilityService:
    """Taking a single cached tool out of service and putting it back.

    Deactivation is operational state, not configuration: discovery never
    writes it, the configuration document does not carry it, and approving a
    change leaves it alone. Curation, overrides and history are kept.
    """

    def __init__(self, uow: UnitOfWork, *, serving: ToolServingSettings) -> None:
        self._uow = uow
        self._serving = serving

    async def deactivate(
        self, server_name: str, tool_name: str, *, principal: Principal
    ) -> ToolRead:
        """Stop serving the tool in every bundle; a second deactivation changes nothing."""
        server, tool = await self._tool(server_name, tool_name)
        if tool.deactivated_at is None:
            tool.deactivated_at = utcnow()
            await self._record(server, tool, TOOL_DEACTIVATED, principal)
        return ToolRead.of(tool, server, self._serving)

    async def activate(self, server_name: str, tool_name: str, *, principal: Principal) -> ToolRead:
        """Serve the tool again, with its curation; an active tool is left as it is."""
        server, tool = await self._tool(server_name, tool_name)
        if tool.deactivated_at is not None:
            tool.deactivated_at = None
            await self._record(server, tool, TOOL_ACTIVATED, principal)
        return ToolRead.of(tool, server, self._serving)

    async def _record(
        self, server: McpServer, tool: Tool, action: str, principal: Principal
    ) -> None:
        self._uow.tools.add(tool)
        self._uow.audit_records.add(
            AuditRecord.management_event(
                action,
                user_id=uuid.UUID(principal.user_id) if principal.user_id else None,
                api_key_id=uuid.UUID(principal.api_key_id) if principal.api_key_id else None,
                auth_method=None,
            ).model_copy(update={"server_name": server.name, "tool_name": tool.name})
        )
        await invalidate_server_bundles(self._uow, server.id)
        await self._uow.commit()

    async def _tool(self, server_name: str, tool_name: str) -> tuple[McpServer, Tool]:
        server = await self._uow.servers.by_name(server_name)
        if server is None:
            raise NotFoundError("server not found")
        tool = await self._uow.tools.named(server.id, tool_name)
        if tool is None:
            raise NotFoundError("tool not found")
        return server, tool
