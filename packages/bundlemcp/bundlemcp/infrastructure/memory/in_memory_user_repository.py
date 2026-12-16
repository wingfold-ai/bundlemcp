from collections import Counter

from bundlemcp.application.contracts.persistence.issuer_user_count import IssuerUserCount
from bundlemcp.application.contracts.persistence.page_slice import PageSlice
from bundlemcp.application.management.user_filter import UserFilter
from bundlemcp.application.management.user_sort import UserSort
from bundlemcp.domain.access.user import User
from bundlemcp.infrastructure.memory.in_memory_consent_repository import (
    InMemoryConsentRepository,
)
from bundlemcp.infrastructure.memory.in_memory_repository import InMemoryRepository


class InMemoryUserRepository(InMemoryRepository[User]):
    def __init__(self, consents: InMemoryConsentRepository | None = None) -> None:
        super().__init__()
        self._consents = consents or InMemoryConsentRepository()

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
