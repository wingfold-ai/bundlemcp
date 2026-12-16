import uuid
from datetime import datetime
from typing import Self

from pydantic import Field

from bundlemcp.application.schemas.common.entity_read import EntityRead
from bundlemcp.domain.access.user import User


class UserRead(EntityRead):
    """A user provisioned from the identity provider at login."""

    id: uuid.UUID = Field(description="Identifier of the user")
    issuer: str = Field(description="Issuer of the identity provider the user signed in with")
    subject: str = Field(description="The user's subject identifier at that identity provider")
    email: str | None = Field(description="Email claim from the identity provider, if it sent one")
    display_name: str | None = Field(description="Display name from the identity provider")
    is_admin: bool = Field(
        description="Whether the user held admin rights at their most recent login"
    )
    is_active: bool = Field(
        description="Whether the user may authenticate; deactivating also ends their sessions"
    )
    created_at: datetime = Field(description="When the user was first provisioned")

    @classmethod
    def from_entity(cls, entity: object) -> Self:
        if not isinstance(entity, User):
            raise TypeError("UserRead is built from a User")
        return cls(
            id=entity.id,
            issuer=entity.oidc_issuer,
            subject=entity.oidc_sub,
            email=entity.email,
            display_name=entity.display_name,
            is_admin=entity.is_admin,
            is_active=entity.is_active,
            created_at=entity.created_at,
        )
