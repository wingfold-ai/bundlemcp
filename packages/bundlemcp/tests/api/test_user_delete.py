"""Deleting a user through the management API (AUTH-41, MGMT-7, OPS-18)."""

import uuid

import pytest
from bundlemcp.infrastructure.postgres.engine import session_factory
from bundlemcp.infrastructure.postgres.rows.audit_record_row import AuditRecordRow
from bundlemcp.infrastructure.postgres.rows.user_row import UserRow

from tests.conftest import SERVICE_KEY, seed_api_key, serving

SERVICE = {"Authorization": f"Bearer {SERVICE_KEY}"}


@pytest.fixture
async def gw(engine, redis):
    await seed_api_key(engine, SERVICE_KEY)
    async with session_factory(engine)() as db:
        member = UserRow(oidc_issuer="http://idp", oidc_sub="member", email="m@example.com")
        db.add(member)
        await db.commit()
        await db.refresh(member)
        db.add(
            AuditRecordRow(
                endpoint_name="e",
                bundle_name="b",
                tool_name="search",
                user_id=member.id,
                status="success",
            )
        )
        await db.commit()
    async with serving(engine, redis, bearer=SERVICE_KEY) as (http, _app):
        yield http, member.id


async def test_auth41_mgmt7_ops18_service_key_deletes_and_history_stays(gw):
    """AUTH-41/MGMT-7/OPS-18: DELETE answers 204, the user is gone from the list and by id, their
    tool-call record stays with no user, and user.deleted names the key and the deleted id."""
    http, member = gw
    assert (await http.delete(f"/api/v1/users/{member}", headers=SERVICE)).status_code == 204
    listed = (await http.get("/api/v1/users", headers=SERVICE)).json()["items"]
    assert str(member) not in {u["id"] for u in listed}

    calls = (await http.get("/api/v1/audit-records?kind=tool_call", headers=SERVICE)).json()
    [call] = calls["items"]
    assert call["user_id"] is None and call["tool_name"] == "search"

    deleted = await http.get(f"/api/v1/audit-records?target_user_id={member}", headers=SERVICE)
    [record] = deleted.json()["items"]
    assert record["action"] == "user.deleted"
    assert record["kind"] == "management"
    assert record["api_key_id"] is not None and record["user_id"] is None


async def test_auth41_unknown_or_already_deleted_user_is_not_found(gw):
    """AUTH-41: deleting a user that does not exist, or no longer does, answers 404."""
    http, member = gw
    assert (await http.delete(f"/api/v1/users/{uuid.uuid4()}", headers=SERVICE)).status_code == 404
    await http.delete(f"/api/v1/users/{member}", headers=SERVICE)
    assert (await http.delete(f"/api/v1/users/{member}", headers=SERVICE)).status_code == 404


async def test_auth41_a_key_without_full_access_cannot_delete(gw):
    """AUTH-41: deleting needs full access; a key scoped to users:write is refused."""
    http, member = gw
    created = await http.post(
        "/api/v1/api-keys",
        json={"name": "scoped", "kind": "service", "scopes": ["read", "upstreams:write"]},
        headers=SERVICE,
    )
    assert created.status_code == 201, created.text
    scoped = {"Authorization": f"Bearer {created.json()['key']}"}
    assert (await http.delete(f"/api/v1/users/{member}", headers=scoped)).status_code == 403
    assert (await http.get("/api/v1/users", headers=SERVICE)).json()["total"] == 1


async def test_auth41_route_says_deletion_does_not_keep_anyone_out(gw):
    """AUTH-41: the route's description says a deleted person can come back and names
    deactivation for keeping them out."""
    http, _member = gw
    spec = (await http.get("/api/v1/openapi.json")).json()
    described = spec["paths"]["/api/v1/users/{user_id}"]["delete"]["description"]
    assert "does **not** keep a person out" in described
    assert ":deactivate" in described
