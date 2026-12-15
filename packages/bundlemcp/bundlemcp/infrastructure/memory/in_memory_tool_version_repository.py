import uuid
from collections.abc import Iterable

from bundlemcp.domain.servers.tool_version import ToolVersion
from bundlemcp.infrastructure.memory.in_memory_repository import InMemoryRepository


class InMemoryToolVersionRepository(InMemoryRepository[ToolVersion]):
    """Tool versions in a dict; a tool's history is deleted only when asked."""

    async def for_tool(self, tool_id: uuid.UUID) -> list[ToolVersion]:
        return sorted(self.where(lambda v: v.tool_id == tool_id), key=lambda v: -v.version)

    async def keep_newest(self, tool_id: uuid.UUID, keep: int) -> int:
        dropped = (await self.for_tool(tool_id))[keep:]
        for version in dropped:
            await self.delete(version)
        return len(dropped)

    async def delete_for_tools(self, tool_ids: Iterable[uuid.UUID]) -> None:
        ids = set(tool_ids)
        for version in self.where(lambda v: v.tool_id in ids):
            await self.delete(version)
