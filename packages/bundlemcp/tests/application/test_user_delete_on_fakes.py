"""Deleting a user on the in-memory unit of work (AUTH-41, OPS-18)."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from bundlemcp.application.errors import ConflictError, NotFoundError
from bundlemcp.application.management.audit_filter import AuditFilter
from bundlemcp.application.management.user_service import USER_DELETED, UserService
from bundlemcp.domain.access.principal import Principal
from bundlemcp.domain.access.principal_kind import PrincipalKind
from bundlemcp.domain.access.user import User
from bundlemcp.domain.audit.audit_kind import AuditKind
from bundlemcp.domain.oauth.oauth_access_token import OAuthAccessToken
from bundlemcp.domain.oauth.oauth_consent import OAuthConsent
from bundlemcp.domain.upstream_oauth.upstream_oauth_token import UpstreamOAuthToken
from bundlemcp.infrastructure.memory.in_memory_unit_of_work import InMemoryUnitOfWork
from bundlemcp.infrastructure.memory.manual_clock import ManualClock

INSTANT = datetime(2026, 12, 16, 12, tzinfo=UTC)
ENDPOINT = uuid.uuid4()
SERVER = uuid.uuid4()


def _setup() -> tuple[InMemoryUnitOfWork, User, User, UserService]:
    uow = InMemoryUnitOfWork()
    admin = uow.users.add(User(oidc_issuer="http://idp", oidc_sub="admin", is_admin=True))
    member = uow.users.add(User(oidc_issuer="http://idp", oidc_sub="member"))
    uow.consents.add(OAuthConsent(user_id=member.id, client_id="c", endpoint_id=ENDPOINT))
    uow.oauth_tokens.add(
        OAuthAccessToken(
            access_token_hash="at",
            client_id="c",
            user_id=member.id,
            endpoint_id=ENDPOINT,
            expires_at=INSTANT + timedelta(hours=1),
        )
    )
    uow.upstream_tokens.add(
        UpstreamOAuthToken(server_id=SERVER, user_id=member.id, tokens_encrypted="t")
    )
    return uow, admin, member, UserService(uow, clock=ManualClock(INSTANT))


def _admin(user: User) -> Principal:
    return Principal(kind=PrincipalKind.ADMIN, user_id=str(user.id))


async def test_auth41_delete_removes_the_user_and_their_grants():
    """AUTH-41: the user is gone, with their consent, token and upstream connection."""
    uow, admin, member, users = _setup()
    await users.delete(member.id, actor=_admin(admin))
    assert await uow.users.get(member.id) is None
    assert await uow.consents.active_for_user(member.id) == []
    assert await uow.oauth_tokens.by_access_hash("at") is None
    assert await uow.upstream_tokens.find(SERVER, member.id) is None
    assert uow.committed == 1


async def test_auth41_ops18_deletion_is_recorded_with_actor_and_target():
    """AUTH-41/OPS-18: one user.deleted management record names the admin and the deleted id."""
    uow, admin, member, users = _setup()
    await users.delete(member.id, actor=_admin(admin))
    page = await uow.audit_records.page(AuditFilter(target_user_id=member.id), offset=0, limit=10)
    [record] = page.items
    assert (record.kind, record.action) == (AuditKind.MANAGEMENT, USER_DELETED)
    assert (record.user_id, record.api_key_id) == (admin.id, None)


async def test_auth41_a_service_key_deletes_and_is_named():
    """AUTH-41: a service key may delete; the record names the key."""
    uow, _admin_user, member, users = _setup()
    key = uuid.uuid4()
    await users.delete(member.id, actor=Principal(kind=PrincipalKind.SERVICE, api_key_id=str(key)))
    [record] = (await uow.audit_records.page(AuditFilter(), offset=0, limit=10)).items
    assert (record.user_id, record.api_key_id, record.target_user_id) == (None, key, member.id)


async def test_auth41_an_admin_cannot_delete_their_own_user():
    """AUTH-41: deleting the session's own user is a conflict and changes nothing."""
    uow, admin, _member, users = _setup()
    with pytest.raises(ConflictError):
        await users.delete(admin.id, actor=_admin(admin))
    assert await uow.users.get(admin.id) is not None
    assert uow.committed == 0


async def test_auth41_unknown_user_is_not_found():
    """AUTH-41: an id that names no user, or one already deleted, is not found."""
    _uow, admin, member, users = _setup()
    with pytest.raises(NotFoundError):
        await users.delete(uuid.uuid4(), actor=_admin(admin))
    await users.delete(member.id, actor=_admin(admin))
    with pytest.raises(NotFoundError):
        await users.delete(member.id, actor=_admin(admin))


async def test_auth41_nothing_is_committed_when_the_delete_fails():
    """AUTH-41: a failing delete commits nothing, so the user stays as they were."""
    uow, admin, member, users = _setup()

    async def failing_delete(entity):
        raise RuntimeError("store unavailable")

    uow.users.delete = failing_delete  # type: ignore[method-assign]
    with pytest.raises(RuntimeError):
        await users.delete(member.id, actor=_admin(admin))
    assert uow.committed == 0
    assert await uow.users.get(member.id) is not None
