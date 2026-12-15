import uuid
from collections.abc import Iterable
from typing import Protocol, runtime_checkable

from bundlemcp.application.contracts.persistence.repository import Repository
from bundlemcp.domain.servers.tool_version import ToolVersion


@runtime_checkable
class ToolVersionRepository(Repository[ToolVersion], Protocol):
    """The definitions each cached tool has had, deleted with the tool."""

    async def for_tool(self, tool_id: uuid.UUID) -> list[ToolVersion]:
        """Every kept version of one tool, newest first."""
        ...

    async def keep_newest(self, tool_id: uuid.UUID, keep: int) -> int:
        """Delete all but the newest ``keep`` versions of a tool; how many were deleted."""
        ...

    async def delete_for_tools(self, tool_ids: Iterable[uuid.UUID]) -> None:
        """Delete every version of the given tools."""
        ...
