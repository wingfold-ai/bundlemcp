from sqlalchemy import ColumnElement, exists, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from bundlemcp.application.contracts.persistence.issuer_user_count import IssuerUserCount
from bundlemcp.application.contracts.persistence.page_slice import PageSlice
from bundlemcp.application.management.user_filter import UserFilter
from bundlemcp.application.management.user_sort import UserSort
from bundlemcp.domain.access.user import User
from bundlemcp.infrastructure.postgres.rows.oauth_consent_row import OAuthConsentRow
from bundlemcp.infrastructure.postgres.rows.user_row import UserRow
from bundlemcp.infrastructure.postgres.sqlalchemy_repository import SqlAlchemyRepository


class SqlAlchemyUserRepository(SqlAlchemyRepository[User, UserRow]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, User, UserRow)

    async def by_subject(self, issuer: str, sub: str) -> User | None:
        return await self.one(UserRow.oidc_issuer == issuer, UserRow.oidc_sub == sub)

    async def page(self, filter_: UserFilter, *, offset: int, limit: int) -> PageSlice[User]:
        created, id_ = UserRow.created_at, UserRow.id
        order_by = (
            (created.desc(), id_.desc())  # type: ignore[attr-defined]
            if filter_.sort == UserSort.NEWEST_FIRST
            else (created, id_)
        )
        return await super().page(
            *self._criteria(filter_), offset=offset, limit=limit, order_by=order_by
        )

    async def delete(self, entity: User) -> None:
        # the foreign keys remove consents, tokens, codes and upstream tokens, and clear the
        # user from audit records
        await super().delete(entity)

    async def issuer_counts(self) -> list[IssuerUserCount]:
        statement = (
            select(UserRow.oidc_issuer, func.count())
            .group_by(UserRow.oidc_issuer)
            .order_by(UserRow.oidc_issuer)
        )
        rows = (await self._session.execute(statement)).all()
        return [IssuerUserCount(issuer=issuer, users=users) for issuer, users in rows]

    @staticmethod
    def _criteria(filter_: UserFilter) -> list[ColumnElement[bool]]:
        clauses: list[ColumnElement[bool]] = []
        if filter_.q is not None:
            # autoescape makes %, _ and the escape character in the search text literal
            searches = [
                UserRow.email.icontains(filter_.q, autoescape=True),  # type: ignore[union-attr]
                UserRow.display_name.icontains(filter_.q, autoescape=True),  # type: ignore[union-attr]
                UserRow.oidc_sub == filter_.q,
            ]
            if filter_.q_as_id is not None:
                searches.append(UserRow.id == filter_.q_as_id)
            clauses.append(or_(*searches))
        if filter_.issuer is not None:
            clauses.append(UserRow.oidc_issuer == filter_.issuer)
        if filter_.is_admin is not None:
            clauses.append(UserRow.is_admin == filter_.is_admin)
        if filter_.is_active is not None:
            clauses.append(UserRow.is_active == filter_.is_active)
        if filter_.has_consents is not None:
            active_consent = exists().where(
                OAuthConsentRow.user_id == UserRow.id,
                OAuthConsentRow.revoked_at.is_(None),  # type: ignore[union-attr]
            )
            clauses.append(active_consent if filter_.has_consents else ~active_consent)
        if filter_.created_from is not None:
            clauses.append(UserRow.created_at >= filter_.created_from)
        if filter_.created_to is not None:
            clauses.append(UserRow.created_at <= filter_.created_to)
        return clauses
