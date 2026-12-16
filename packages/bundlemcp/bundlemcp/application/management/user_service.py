"""User admin business logic: listing, deactivation cascade, deletion, consent management."""

from __future__ import annotations

import uuid

from bundlemcp.application.contracts.persistence.unit_of_work import UnitOfWork
from bundlemcp.application.errors import ConflictError, NotFoundError
from bundlemcp.application.management.user_filter import UserFilter
from bundlemcp.application.schemas import ConsentRead, Page, UserIssuerRead, UserRead
from bundlemcp.domain.access.principal import Principal
from bundlemcp.domain.audit.audit_record import AuditRecord
from bundlemcp.domain.oauth.oauth_consent import OAuthConsent
from bundlemcp.domain.shared.clock import Clock

USER_DELETED = "user.deleted"


class UserService:
    def __init__(self, uow: UnitOfWork, *, clock: Clock) -> None:
        self._uow = uow
        self._clock = clock

    async def list(self, filter_: UserFilter, *, offset: int, limit: int) -> Page[UserRead]:
        page_slice = await self._uow.users.page(filter_, offset=offset, limit=limit)
        return Page.of(page_slice, offset=offset, limit=limit, read=UserRead.from_entity)

    async def issuers(self) -> list[UserIssuerRead]:
        """Every identity provider issuer that has users, with how many, ordered by issuer."""
        counts = await self._uow.users.issuer_counts()
        return [UserIssuerRead(issuer=c.issuer, users=c.users) for c in counts]

    async def deactivate(self, user_id: uuid.UUID) -> UserRead:
        """Deactivation revokes tokens, consents, upstream connections and (implicitly) sessions.

        Admin browser sessions are re-validated against is_active on each request,
        so revoking is_active logs them out too. The user's upstream OAuth tokens
        are deleted, so neither their calls nor discovery of a per-user upstream
        can use them.
        """
        user = await self._uow.users.get(user_id)
        if user is None:
            raise NotFoundError("user not found")
        user.is_active = False
        self._uow.users.add(user)
        await self._uow.oauth_tokens.revoke_for_user(user_id)
        await self._uow.consents.revoke_for_user(user_id, at=self._clock.now())
        await self._uow.upstream_tokens.delete_for_user(user_id)
        await self._uow.commit()
        await self._uow.refresh(user)
        return UserRead.from_entity(user)

    async def delete(self, user_id: uuid.UUID, *, actor: Principal) -> None:
        """Forget a user: revoke what deactivation revokes, then remove the user and all they own.

        Deleting does not keep the person out: their next sign-in at the identity provider
        provisions a new user. An admin cannot delete the user of their own session. The
        deletion is audited with the actor and the deleted id, and nothing else about the user.
        """
        user = await self._uow.users.get(user_id)
        if user is None:
            raise NotFoundError("user not found")
        if actor.user_id is not None and uuid.UUID(actor.user_id) == user_id:
            raise ConflictError("an admin cannot delete their own user")
        await self._uow.oauth_tokens.revoke_for_user(user_id)
        await self._uow.consents.revoke_for_user(user_id, at=self._clock.now())
        await self._uow.upstream_tokens.delete_for_user(user_id)
        self._uow.audit_records.add(
            AuditRecord.management_event(
                USER_DELETED,
                user_id=uuid.UUID(actor.user_id) if actor.user_id else None,
                api_key_id=uuid.UUID(actor.api_key_id) if actor.api_key_id else None,
                auth_method=None,
                target_user_id=user_id,
            )
        )
        await self._uow.users.delete(user)
        await self._uow.commit()

    async def activate(self, user_id: uuid.UUID) -> UserRead:
        """Let a deactivated user sign in again.

        Nothing revoked at deactivation is restored: the user consents to
        clients and connects upstream accounts afresh.
        """
        user = await self._uow.users.get(user_id)
        if user is None:
            raise NotFoundError("user not found")
        user.is_active = True
        self._uow.users.add(user)
        await self._uow.commit()
        await self._uow.refresh(user)
        return UserRead.from_entity(user)

    async def list_consents(self, user_id: uuid.UUID) -> list[ConsentRead]:
        rows = await self._uow.consents.active_for_user(user_id)
        return [ConsentRead.from_entity(c) for c in rows]

    async def revoke_consent(self, user_id: uuid.UUID, consent_id: uuid.UUID) -> None:
        """Revoking a consent also revokes the tokens issued under it."""
        consent = await self._uow.consents.find(user_id, consent_id)
        if consent is None:
            return
        await self._revoke(user_id, consent)

    async def revoke_own_consent(self, user_id: uuid.UUID, consent_id: uuid.UUID) -> None:
        """A user revoking one of their own consents; anyone else's is not found to them."""
        consent = await self._uow.consents.find(user_id, consent_id)
        if consent is None:
            raise NotFoundError("consent not found")
        await self._revoke(user_id, consent)

    async def _revoke(self, user_id: uuid.UUID, consent: OAuthConsent) -> None:
        consent.revoked_at = self._clock.now()
        self._uow.consents.add(consent)
        await self._uow.oauth_tokens.revoke_for_consent(
            user_id, consent.client_id, consent.endpoint_id
        )
        await self._uow.commit()
