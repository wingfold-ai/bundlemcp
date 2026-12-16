import uuid
from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from bundlemcp.application.management.user_sort import UserSort
from bundlemcp.domain.access.user import User


class UserFilter(BaseModel):
    """The narrowing and order a listing of users may ask for; every field is optional."""

    q: str | None = Field(
        default=None,
        description="Users whose email or display name contains this text, ignoring case, or "
        "whose id or identity provider subject equals it exactly. Blank text is ignored",
    )
    issuer: str | None = Field(
        default=None, description="Only users from the identity provider with this issuer"
    )
    is_admin: bool | None = Field(default=None, description="Only admins (true) or non-admins")
    is_active: bool | None = Field(
        default=None, description="Only active (true) or deactivated (false) users"
    )
    has_consents: bool | None = Field(
        default=None,
        description="Only users who hold at least one active OAuth consent (true), that is who "
        "connected a client, or who hold none (false)",
    )
    created_from: datetime | None = Field(
        default=None, description="Earliest provisioning time included"
    )
    created_to: datetime | None = Field(
        default=None, description="Latest provisioning time included"
    )
    sort: UserSort = Field(
        default=UserSort.OLDEST_FIRST,
        description="created lists the oldest users first, -created the newest first",
    )

    @field_validator("q")
    @classmethod
    def _blank_is_no_search(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip() or None

    @property
    def q_as_id(self) -> uuid.UUID | None:
        """The search text read as a user id, when it is one."""
        if self.q is None:
            return None
        try:
            return uuid.UUID(self.q)
        except ValueError:
            return None

    def matches(self, user: User, *, has_active_consent: bool) -> bool:
        """Whether a user passes every narrowing this filter sets.

        The time range includes both ends. The caller says whether the user holds an
        active consent, which the user record alone does not show.
        """
        return (
            self._matches_search(user)
            and (self.issuer is None or user.oidc_issuer == self.issuer)
            and (self.is_admin is None or user.is_admin == self.is_admin)
            and (self.is_active is None or user.is_active == self.is_active)
            and (self.has_consents is None or has_active_consent == self.has_consents)
            and (self.created_from is None or user.created_at >= self.created_from)
            and (self.created_to is None or user.created_at <= self.created_to)
        )

    def _matches_search(self, user: User) -> bool:
        if self.q is None:
            return True
        needle = self.q.casefold()
        return (
            needle in (user.email or "").casefold()
            or needle in (user.display_name or "").casefold()
            or user.oidc_sub == self.q
            or user.id == self.q_as_id
        )
