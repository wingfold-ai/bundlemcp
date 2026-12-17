import uuid

from bundlemcp.application.contracts.persistence.unit_of_work import UnitOfWork
from bundlemcp.application.errors import ConflictError, NotFoundError
from bundlemcp.application.schemas import Page, ToolRead, ToolVersionRead, ToolVersionRef
from bundlemcp.application.serving.bundle_invalidation import invalidate_server_bundles
from bundlemcp.domain.access.principal import Principal
from bundlemcp.domain.audit.audit_record import AuditRecord
from bundlemcp.domain.servers.mcp_server import McpServer
from bundlemcp.domain.servers.tool import Tool
from bundlemcp.domain.servers.tool_serving import ToolServing
from bundlemcp.domain.servers.tool_serving_settings import ToolServingSettings

TOOL_ACKNOWLEDGED = "tool.acknowledged"


class ToolHistoryService:
    """What discovery recorded about how cached tools changed, and acknowledging it.

    Acknowledging records that an admin reviewed, and so approved, the current definition:
    a tool that was awaiting approval is served from then on.
    """

    def __init__(self, uow: UnitOfWork, *, serving: ToolServingSettings) -> None:
        self._uow = uow
        self._serving = serving

    async def versions(self, server_name: str, tool_name: str) -> list[ToolVersionRead]:
        """Every kept definition of the tool, newest first."""
        _, tool = await self._tool(server_name, tool_name)
        return [ToolVersionRead.of(v) for v in await self._uow.tool_versions.for_tool(tool.id)]

    async def acknowledge(
        self, server_name: str, tool_name: str, *, principal: Principal
    ) -> ToolRead:
        """Record the tool's current definition as reviewed, against the acting caller."""
        server, tool = await self._tool(server_name, tool_name)
        awaiting = self._approve(server, tool, principal)
        if awaiting:
            await invalidate_server_bundles(self._uow, server.id)
        await self._uow.commit()
        return ToolRead.of(tool, server, self._serving)

    async def acknowledge_all(
        self, server_name: str, tools: list[ToolVersionRef], *, principal: Principal
    ) -> list[ToolRead]:
        """Approve the named tools of one server at the versions the caller reviewed.

        All or nothing: a tool the server does not have, or one whose definition changed
        again since the caller saw it, refuses the whole request. A named tool no longer
        marked changed at that version is left as it is. Returns the tools approved.
        """
        server = await self._uow.servers.by_name(server_name)
        if server is None:
            raise NotFoundError("server not found")
        found: list[Tool] = []
        for ref in tools:
            tool = await self._uow.tools.named(server.id, ref.name)
            if tool is None:
                raise NotFoundError(f"tool not found: {ref.name}")
            if tool.version != ref.version:
                raise ConflictError(
                    f"tool {ref.name} changed again: version {ref.version} was reviewed, the "
                    f"current one is {tool.version}; nothing was approved"
                )
            found.append(tool)
        approved = [tool for tool in found if tool.is_changed]
        awaiting = [self._approve(server, tool, principal) for tool in approved]
        if any(awaiting):
            await invalidate_server_bundles(self._uow, server.id)
        await self._uow.commit()
        return [ToolRead.of(tool, server, self._serving) for tool in approved]

    def _approve(self, server: McpServer, tool: Tool, principal: Principal) -> bool:
        """Acknowledge the tool and stage its audit record; True when it was awaiting approval."""
        awaiting = ToolServing.of(server, tool, self._serving) == ToolServing.AWAITING_APPROVAL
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
        return awaiting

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
            read=lambda tool: ToolRead.of(tool, servers[tool.server_id], self._serving),
        )

    async def _tool(self, server_name: str, tool_name: str) -> tuple[McpServer, Tool]:
        server = await self._uow.servers.by_name(server_name)
        if server is None:
            raise NotFoundError("server not found")
        tool = await self._uow.tools.named(server.id, tool_name)
        if tool is None:
            raise NotFoundError("tool not found")
        return server, tool
