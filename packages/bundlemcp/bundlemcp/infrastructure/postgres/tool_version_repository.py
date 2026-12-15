import uuid
from collections.abc import Iterable

from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from bundlemcp.domain.servers.tool_version import ToolVersion
from bundlemcp.infrastructure.postgres.rows.tool_version_row import ToolVersionRow
from bundlemcp.infrastructure.postgres.sqlalchemy_repository import SqlAlchemyRepository


class SqlAlchemyToolVersionRepository(SqlAlchemyRepository[ToolVersion, ToolVersionRow]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, ToolVersion, ToolVersionRow)

    async def for_tool(self, tool_id: uuid.UUID) -> list[ToolVersion]:
        return await self.all(
            ToolVersionRow.tool_id == tool_id,
            order_by=(ToolVersionRow.version.desc(),),  # type: ignore[attr-defined]
        )

    async def keep_newest(self, tool_id: uuid.UUID, keep: int) -> int:
        await self.flush_pending()
        newest = (
            select(ToolVersionRow.version)
            .where(ToolVersionRow.tool_id == tool_id)
            .order_by(ToolVersionRow.version.desc())  # type: ignore[attr-defined]
            .limit(keep)
        )
        kept = list((await self._session.execute(newest)).scalars())
        if len(kept) < keep:
            return 0
        return await self.delete_where(
            ToolVersionRow.tool_id == tool_id,
            ToolVersionRow.version < min(kept),  # type: ignore[operator]
        )

    async def delete_for_tools(self, tool_ids: Iterable[uuid.UUID]) -> None:
        ids = list(tool_ids)
        if ids:
            await self.delete_where(ToolVersionRow.tool_id.in_(ids))  # type: ignore[attr-defined]
