"""Approving several changed tools of one server in one request, through the management API
(UPS-50)."""

from tests.api.test_gateway import _running
from tests.api.test_tool_changes import ADMIN, SwitchableEcho, _acknowledge_all, _echo, _refresh
from tests.conftest import SERVICE_KEY, seed_api_key


async def _two_changed(http, echo: SwitchableEcho) -> dict[str, int]:
    """Both tools of `echo` changed once; their current versions by name."""
    await _refresh(http)
    await _acknowledge_all(http)  # the seeded cache rows differ from the live upstream
    echo.current = _echo("Echo the text, now differently.")
    await _refresh(http)
    tools = (await http.get("/api/v1/upstreams/echo/tools", headers=ADMIN)).json()["items"]
    return {t["name"]: t["version"] for t in tools if t["changed"]}


async def _changed_names(http) -> set[str]:
    items = (await http.get("/api/v1/changed-tools", headers=ADMIN)).json()["items"]
    return {t["name"] for t in items if t["server_name"] == "echo"}


def _body(**versions: int) -> dict:
    return {"tools": [{"name": n, "version": v} for n, v in versions.items()]}


async def test_ups50_approves_the_named_tools_and_records_each(engine, redis):
    """UPS-50: the changed tool is approved in one request with a tool.acknowledged record."""
    await seed_api_key(engine, SERVICE_KEY)
    echo = SwitchableEcho()
    async with _running(engine, redis, client_factory=echo) as (http, _app):
        changed = await _two_changed(http, echo)
        assert set(changed) == {"say"}
        resp = await http.post(
            "/api/v1/upstreams/echo/tools:acknowledge", json=_body(**changed), headers=ADMIN
        )
        assert resp.status_code == 200, resp.text
        assert [(t["name"], t["changed"]) for t in resp.json()] == [("say", False)]
        assert await _changed_names(http) == set()
        records = (
            await http.get("/api/v1/audit-records", params={"kind": "management"}, headers=ADMIN)
        ).json()["items"]
        acknowledged = [
            (r["server_name"], r["tool_name"])
            for r in records
            if r["action"] == "tool.acknowledged"
        ]
        assert ("echo", "say") in acknowledged


async def test_ups50_a_stale_version_is_409_and_approves_nothing(engine, redis):
    """UPS-50: a tool reviewed at an older version refuses the whole request."""
    await seed_api_key(engine, SERVICE_KEY)
    echo = SwitchableEcho()
    async with _running(engine, redis, client_factory=echo) as (http, _app):
        changed = await _two_changed(http, echo)
        stale = {name: version - 1 for name, version in changed.items()}
        resp = await http.post(
            "/api/v1/upstreams/echo/tools:acknowledge",
            json=_body(**stale, count=1),
            headers=ADMIN,
        )
        assert resp.status_code == 409, resp.text
        assert "say changed again" in resp.json()["detail"]
        assert await _changed_names(http) == {"say"}


async def test_ups50_an_unknown_tool_is_404_and_approves_nothing(engine, redis):
    await seed_api_key(engine, SERVICE_KEY)
    echo = SwitchableEcho()
    async with _running(engine, redis, client_factory=echo) as (http, _app):
        changed = await _two_changed(http, echo)
        resp = await http.post(
            "/api/v1/upstreams/echo/tools:acknowledge",
            json=_body(**changed, missing=1),
            headers=ADMIN,
        )
        assert resp.status_code == 404, resp.text
        assert "missing" in resp.json()["detail"]
        assert await _changed_names(http) == {"say"}


async def test_ups50_a_key_without_upstreams_write_is_refused(engine, redis):
    """UPS-50: approving needs upstreams:write; a read-only key is refused."""
    await seed_api_key(engine, SERVICE_KEY)
    echo = SwitchableEcho()
    async with _running(engine, redis, client_factory=echo) as (http, _app):
        changed = await _two_changed(http, echo)
        created = await http.post(
            "/api/v1/api-keys",
            json={"name": "reader", "kind": "service", "scopes": ["read"]},
            headers=ADMIN,
        )
        assert created.status_code == 201, created.text
        reader = {"Authorization": f"Bearer {created.json()['key']}"}
        resp = await http.post(
            "/api/v1/upstreams/echo/tools:acknowledge", json=_body(**changed), headers=reader
        )
        assert resp.status_code == 403, resp.text
        assert await _changed_names(http) == {"say"}


async def test_ups50_duplicate_names_are_422(engine, redis):
    await seed_api_key(engine, SERVICE_KEY)
    async with _running(engine, redis, client_factory=SwitchableEcho()) as (http, _app):
        body = {"tools": [{"name": "say", "version": 1}, {"name": "say", "version": 2}]}
        resp = await http.post("/api/v1/upstreams/echo/tools:acknowledge", json=body, headers=ADMIN)
        assert resp.status_code == 422, resp.text
