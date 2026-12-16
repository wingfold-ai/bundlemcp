"""User admin routes: listing, deactivation cascade, consent revocation."""

import uuid
from typing import Annotated

from fastapi import Depends, status

from bundlemcp.api.http.pagination import PageProvider
from bundlemcp.api.http.route import route
from bundlemcp.api.http.service_providers import UserServiceProvider
from bundlemcp.api.management.controllers.management_controller import ManagementController
from bundlemcp.application.management.user_filter import UserFilter
from bundlemcp.application.schemas import ConsentRead, Page, UserIssuerRead, UserRead
from bundlemcp.domain.access.api_key_scope import FULL

# one query parameter per filter field, parsed straight into the model
UserFilterQuery = Annotated[UserFilter, Depends(UserFilter)]


class UserController(ManagementController):
    prefix = "/users"
    tags = ("users",)

    @route.get("", access=FULL)
    async def list_users(
        self, service: UserServiceProvider, page: PageProvider, filter_: UserFilterQuery
    ) -> Page[UserRead]:
        return await service.list(filter_, offset=page.offset, limit=page.limit)

    @route.get(":issuers", access=FULL)
    async def list_user_issuers(self, service: UserServiceProvider) -> list[UserIssuerRead]:
        """Every identity provider users signed in with, and how many users each."""
        return await service.issuers()

    @route.post("/{user_id}:deactivate", access=FULL)
    async def deactivate_user(self, user_id: uuid.UUID, service: UserServiceProvider) -> UserRead:
        return await service.deactivate(user_id)

    @route.post("/{user_id}:activate", access=FULL)
    async def activate_user(self, user_id: uuid.UUID, service: UserServiceProvider) -> UserRead:
        """Let a deactivated user sign in again; nothing revoked at deactivation comes back."""
        return await service.activate(user_id)

    @route.get("/{user_id}/consents", access=FULL)
    async def list_consents(
        self, user_id: uuid.UUID, service: UserServiceProvider
    ) -> list[ConsentRead]:
        return await service.list_consents(user_id)

    @route.delete(
        "/{user_id}/consents/{consent_id}", status_code=status.HTTP_204_NO_CONTENT, access=FULL
    )
    async def revoke_consent(
        self, user_id: uuid.UUID, consent_id: uuid.UUID, service: UserServiceProvider
    ) -> None:
        await service.revoke_consent(user_id, consent_id)
