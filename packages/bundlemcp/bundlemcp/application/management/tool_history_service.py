import uuid

from bundlemcp.application.contracts.persistence.unit_of_work import UnitOfWork
from bundlemcp.application.errors import NotFoundError
from bundlemcp.application.schemas import Page, ToolRead, ToolVersionRead
from bundlemcp.domain.access.principal import Principal
from bundlemcp.domain.audit.audit_record import AuditRecord
from bundlemcp.domain.servers.mcp_server import McpServer
from bundlemcp.domain.servers.tool import Tool

TOOL_ACKNOWLEDGED = "tool.acknowledged"


class ToolHistoryService:
    """What discovery recorded about how cached tools changed, and acknowledging it.

    Acknowledging only records that an admin reviewed the current definition; what clients
    are served does not depend on it.
    """

    def __init__(self, uow: UnitOfWork) -> None:
        self._uow = uow

    async def versions(self, server_name: str, tool_name: str) -> list[ToolVersionRead]:
        """Every kept definition of the tool, newest first."""
        _, tool = await self._tool(server_name, tool_name)
        return [ToolVersionRead.of(v) for v in await self._uow.tool_versions.for_tool(tool.id)]

    async def acknowledge(
        self, server_name: str, tool_name: str, *, principal: Principal
    ) -> ToolRead:
        """Record the tool's current definition as reviewed, against the acting caller."""
        server, tool = await self._tool(server_name, tool_name)
        tool.acknowledge()
        self._uow.tools.add(tool)
        self._uow.audit_records.add(
            AuditRecord.management_event(
                TOOL_ACKNOWLEDGED,
                user_id=uuid.UUID(principal.user_id) if principal.user_id else None,
                api_key_id=uuid.UUID(principal.api_key_id) if principal.api_key_id else None,
                auth_method=None,
            ).model_copy(update={"server_name": server.name, "tool_name": tool.name})
        )
        await self._uow.commit()
        return ToolRead.of(tool, server)

    async def changed(self, *, offset: int, limit: int) -> Page[ToolRead]:
        """The tools with an unacknowledged change, across every server, oldest change first."""
        page_slice = await self._uow.tools.page_changed(offset=offset, limit=limit)
        servers: dict[uuid.UUID, McpServer] = {}
        for tool in page_slice.items:
            if tool.server_id not in servers:
                server = await self._uow.servers.get(tool.server_id)
                if server is not None:
                    servers[tool.server_id] = server
        return Page.of(
            page_slice,
            offset=offset,
            limit=limit,
            read=lambda tool: ToolRead.of(tool, servers[tool.server_id]),
        )

    async def _tool(self, server_name: str, tool_name: str) -> tuple[McpServer, Tool]:
        server = await self._uow.servers.by_name(server_name)
        if server is None:
            raise NotFoundError("server not found")
        tool = await self._uow.tools.named(server.id, tool_name)
        if tool is None:
            raise NotFoundError("tool not found")
        return server, tool
