"""Deleting a user removes what only they own, alike in memory and in SQL (AUTH-41)."""

import uuid
from collections.abc import AsyncIterator, Callable
from contextlib import AbstractAsyncContextManager
from datetime import UTC, datetime, timedelta

import pytest
from bundlemcp.application.management.audit_filter import AuditFilter
from bundlemcp.domain.access.user import User
from bundlemcp.domain.audit.audit_record import AuditRecord
from bundlemcp.domain.audit.audit_status import AuditStatus
from bundlemcp.domain.bundles.bundle import Bundle
from bundlemcp.domain.endpoints.endpoint import Endpoint
from bundlemcp.domain.oauth.code_challenge_method import CodeChallengeMethod
from bundlemcp.domain.oauth.oauth_access_token import OAuthAccessToken
from bundlemcp.domain.oauth.oauth_authorization_code import OAuthAuthorizationCode
from bundlemcp.domain.oauth.oauth_client import OAuthClient
from bundlemcp.domain.oauth.oauth_consent import OAuthConsent
from bundlemcp.domain.servers.mcp_server import McpServer
from bundlemcp.domain.upstream_oauth.upstream_oauth_token import UpstreamOAuthToken
from bundlemcp.infrastructure.memory.in_memory_unit_of_work import InMemoryUnitOfWorkFactory
from bundlemcp.infrastructure.postgres.engine import session_factory
from bundlemcp.infrastructure.postgres.sqlalchemy_unit_of_work import SqlAlchemyUnitOfWorkFactory

LATER = datetime.now(UTC) + timedelta(hours=1)
GONE = uuid.UUID("10000000-0000-4000-8000-000000000000")
KEPT = uuid.UUID("20000000-0000-4000-8000-000000000000")

Opener = Callable[[], AbstractAsyncContextManager]


@pytest.fixture(params=["memory", "sqlite"])
async def opener(request, engine, redis) -> AsyncIterator[Opener]:
    """Two users who each own one of everything a user can own, and a tool call each."""
    if request.param == "memory":
        units = InMemoryUnitOfWorkFactory()
    else:
        units = SqlAlchemyUnitOfWorkFactory(session_factory(engine), redis)
    async with units.open() as uow:
        bundle = Bundle(name="b")
        uow.bundles.add(bundle)
        server = McpServer(name="s", url="http://upstream/mcp")
        uow.servers.add(server)
        await uow.commit()
        endpoint = Endpoint(name="e", bundle_id=bundle.id)
        uow.endpoints.add(endpoint)
        uow.oauth_clients.add(OAuthClient(client_id="c"))
        for user_id in (GONE, KEPT):
            uow.users.add(User(id=user_id, oidc_issuer="http://idp", oidc_sub=str(user_id)))
        await uow.commit()
        for user_id in (GONE, KEPT):
            owner = user_id.hex
            uow.consents.add(OAuthConsent(user_id=user_id, client_id="c", endpoint_id=endpoint.id))
            uow.oauth_tokens.add(
                OAuthAccessToken(
                    access_token_hash=f"at-{owner}",
                    client_id="c",
                    user_id=user_id,
                    endpoint_id=endpoint.id,
                    expires_at=LATER,
                )
            )
            uow.authorization_codes.add(
                OAuthAuthorizationCode(
                    code_hash=f"code-{owner}",
                    client_id="c",
                    user_id=user_id,
                    endpoint_id=endpoint.id,
                    redirect_uri="http://client/cb",
                    code_challenge="x",
                    code_challenge_method=CodeChallengeMethod.S256,
                    expires_at=LATER,
                )
            )
            uow.upstream_tokens.add(
                UpstreamOAuthToken(server_id=server.id, user_id=user_id, tokens_encrypted="t")
            )
            uow.audit_records.add(
                AuditRecord(
                    endpoint_name="e",
                    bundle_name="b",
                    tool_name="search",
                    user_id=user_id,
                    status=AuditStatus.SUCCESS,
                )
            )
        await uow.commit()
    yield units.open


async def _owned(opener: Opener, user_id: uuid.UUID) -> dict[str, int]:
    async with opener() as uow:
        return {
            "consents": len(await uow.consents.active_for_user(user_id)),
            "token": int(await uow.oauth_tokens.by_access_hash(f"at-{user_id.hex}") is not None),
            "code": int(await uow.authorization_codes.get(f"code-{user_id.hex}") is not None),
            "upstream": int(any(t.user_id == user_id for t in await _upstream_tokens(uow))),
            "audit": (
                await uow.audit_records.page(AuditFilter(user_id=user_id), offset=0, limit=10)
            ).total,
        }


async def _upstream_tokens(uow) -> list[UpstreamOAuthToken]:
    server = await uow.servers.by_name("s")
    return await uow.upstream_tokens.for_server(server.id)


async def test_auth41_delete_removes_the_user_and_what_only_they_own(opener):
    """AUTH-41: the user, their consent, token, code and upstream token go; their tool-call
    record stays and names no user; the other user keeps everything."""
    async with opener() as uow:
        user = await uow.users.get(GONE)
        await uow.users.delete(user)
        await uow.commit()

    async with opener() as uow:
        assert await uow.users.get(GONE) is None
        assert await uow.users.get(KEPT) is not None
        records = (await uow.audit_records.page(AuditFilter(), offset=0, limit=10)).items
        assert len(records) == 2
        assert sorted(str(r.user_id) for r in records) == sorted(["None", str(KEPT)])

    assert await _owned(opener, GONE) == {
        "consents": 0,
        "token": 0,
        "code": 0,
        "upstream": 0,
        "audit": 0,
    }
    assert await _owned(opener, KEPT) == {
        "consents": 1,
        "token": 1,
        "code": 1,
        "upstream": 1,
        "audit": 1,
    }
