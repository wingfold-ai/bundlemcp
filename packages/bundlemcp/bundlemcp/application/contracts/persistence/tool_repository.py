import uuid
from collections.abc import Iterable
from typing import Protocol, runtime_checkable

from bundlemcp.application.contracts.persistence.page_slice import PageSlice
from bundlemcp.application.contracts.persistence.repository import Repository
from bundlemcp.domain.servers.tool import Tool


@runtime_checkable
class ToolRepository(Repository[Tool], Protocol):
    """Tool definitions cached from discovery, owned by their server."""

    async def for_server(self, server_id: uuid.UUID) -> list[Tool]:
        """Every tool of one server, in name order."""
        ...

    async def for_servers(self, server_ids: Iterable[uuid.UUID]) -> list[Tool]:
        """Every tool of the given servers, in name order."""
        ...

    async def named(self, server_id: uuid.UUID, name: str) -> Tool | None:
        """One server's tool by the name the server reports, if it is cached."""
        ...

    async def page_changed(self, *, offset: int, limit: int) -> PageSlice[Tool]:
        """One page of the tools with an unacknowledged change, oldest change first."""
        ...

    async def page_for_server(
        self, server_id: uuid.UUID, *, offset: int, limit: int
    ) -> PageSlice[Tool]:
        """One page of a server's tools in name order, plus the total."""
        ...
