from collections import Counter

from bundlemcp.application.contracts.persistence.issuer_user_count import IssuerUserCount
from bundlemcp.application.contracts.persistence.page_slice import PageSlice
from bundlemcp.application.management.user_filter import UserFilter
from bundlemcp.application.management.user_sort import UserSort
from bundlemcp.domain.access.user import User
from bundlemcp.infrastructure.memory.in_memory_audit_repository import InMemoryAuditRepository
from bundlemcp.infrastructure.memory.in_memory_authorization_code_repository import (
    InMemoryAuthorizationCodeRepository,
)
from bundlemcp.infrastructure.memory.in_memory_consent_repository import (
    InMemoryConsentRepository,
)
from bundlemcp.infrastructure.memory.in_memory_oauth_token_repository import (
    InMemoryOAuthTokenRepository,
)
from bundlemcp.infrastructure.memory.in_memory_repository import InMemoryRepository
from bundlemcp.infrastructure.memory.in_memory_upstream_token_repository import (
    InMemoryUpstreamTokenRepository,
)


class InMemoryUserRepository(InMemoryRepository[User]):
    """Users, holding the repositories of what each user owns so a delete cascades as in SQL."""

    def __init__(
        self,
        consents: InMemoryConsentRepository,
        *,
        oauth_tokens: InMemoryOAuthTokenRepository,
        authorization_codes: InMemoryAuthorizationCodeRepository,
        upstream_tokens: InMemoryUpstreamTokenRepository,
        audit_records: InMemoryAuditRepository,
    ) -> None:
        super().__init__()
        self._consents = consents
        self._oauth_tokens = oauth_tokens
        self._authorization_codes = authorization_codes
        self._upstream_tokens = upstream_tokens
        self._audit_records = audit_records

    async def delete(self, entity: User) -> None:
        await super().delete(entity)
        owned_by = entity.id
        for consent in self._consents.where(lambda c: c.user_id == owned_by):
            await self._consents.delete(consent)
        for token in self._oauth_tokens.where(lambda t: t.user_id == owned_by):
            await self._oauth_tokens.delete(token)
        for code in self._authorization_codes.where(lambda c: c.user_id == owned_by):
            await self._authorization_codes.delete(code)
        await self._upstream_tokens.delete_for_user(owned_by)
        for record in self._audit_records.where(lambda r: r.user_id == owned_by):
            record.user_id = None

    async def by_subject(self, issuer: str, sub: str) -> User | None:
        return self.first(lambda u: u.oidc_issuer == issuer and u.oidc_sub == sub)

    async def page(self, filter_: UserFilter, *, offset: int, limit: int) -> PageSlice[User]:
        consenting = {c.user_id for c in self._consents.where(lambda c: c.is_active)}
        matching = self.where(lambda u: filter_.matches(u, has_active_consent=u.id in consenting))
        ordered = sorted(
            matching,
            key=lambda u: (u.created_at, str(u.id)),
            reverse=filter_.sort == UserSort.NEWEST_FIRST,
        )
        return PageSlice(items=ordered[offset : offset + limit], total=len(ordered))

    async def issuer_counts(self) -> list[IssuerUserCount]:
        counts = Counter(u.oidc_issuer for u in self.where(lambda _: True))
        return [IssuerUserCount(issuer=i, users=n) for i, n in sorted(counts.items())]
