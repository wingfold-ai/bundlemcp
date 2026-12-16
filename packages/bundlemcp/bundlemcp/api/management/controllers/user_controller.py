"""User admin routes: listing, deactivation cascade, consent revocation."""

import uuid
from typing import Annotated

from fastapi import Depends, status

from bundlemcp.api.http.management_auth import PrincipalProvider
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

    @route.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT, access=FULL)
    async def delete_user(
        self, user_id: uuid.UUID, service: UserServiceProvider, principal: PrincipalProvider
    ) -> None:
        """Forget a user: end their sessions, revoke their OAuth tokens, consents and upstream
        connections, then remove the user and everything only they own. Audit records stay
        and no longer name them; the deletion is recorded as `user.deleted` with the deleted id.

        Deleting does **not** keep a person out. If they can still sign in at the identity
        provider, their next sign-in creates a new user with a new id and none of the deleted
        user's consents or connections. To keep someone out, use `:deactivate` instead.
        An admin cannot delete the user of their own session (409).
        """
        await service.delete(user_id, actor=principal)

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
