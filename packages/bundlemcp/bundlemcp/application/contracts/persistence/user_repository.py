from typing import Protocol, runtime_checkable

from bundlemcp.application.contracts.persistence.issuer_user_count import IssuerUserCount
from bundlemcp.application.contracts.persistence.page_slice import PageSlice
from bundlemcp.application.contracts.persistence.repository import Repository
from bundlemcp.application.management.user_filter import UserFilter
from bundlemcp.domain.access.user import User


@runtime_checkable
class UserRepository(Repository[User], Protocol):
    """Users provisioned from the identity provider."""

    async def by_subject(self, issuer: str, sub: str) -> User | None:
        """The user the identity provider knows under this issuer and subject, or None."""
        ...

    async def page(self, filter_: UserFilter, *, offset: int, limit: int) -> PageSlice[User]:
        """One page of the users the filter matches, in its order, plus their total."""
        ...

    async def delete(self, entity: User) -> None:
        """Remove the user and everything only they own.

        Their consents, OAuth tokens, authorization codes and upstream OAuth tokens go with
        them; audit records stay and no longer name them as the caller.
        """
        ...

    async def issuer_counts(self) -> list[IssuerUserCount]:
        """Every issuer that has users, with how many, ordered by issuer."""
        ...
