"""Approving several changed tools of one server at once, on the in-memory fakes (UPS-50)."""

import uuid

import pytest
from bundlemcp.application.contracts.upstream.upstream_probe import ProbeResult
from bundlemcp.application.discovery.discovery_service import DiscoveryService
from bundlemcp.application.errors import ConflictError, NotFoundError
from bundlemcp.application.management.bundle_service import BundleService
from bundlemcp.application.management.server_service import ServerService
from bundlemcp.application.management.tool_history_service import (
    TOOL_ACKNOWLEDGED,
    ToolHistoryService,
)
from bundlemcp.application.schemas import (
    BundleServerUpdate,
    BundleUpsert,
    ServerUpsert,
    ToolAcknowledgeAll,
    ToolVersionRef,
)
from bundlemcp.domain.access.principal import Principal
from bundlemcp.domain.access.principal_kind import PrincipalKind
from bundlemcp.domain.audit.audit_kind import AuditKind
from bundlemcp.domain.servers.probed_tool import ProbedTool
from bundlemcp.domain.servers.tool_approval_policy import ToolApprovalPolicy
from bundlemcp.domain.servers.tool_serving import ToolServing
from bundlemcp.domain.servers.tool_serving_settings import ToolServingSettings
from bundlemcp.domain.shared.system_clock import SystemClock
from bundlemcp.infrastructure.memory.in_memory_unit_of_work import (
    InMemoryUnitOfWork,
    InMemoryUnitOfWorkFactory,
)
from bundlemcp.infrastructure.memory.noop_tool_discovery import NoopToolDiscovery
from pydantic import ValidationError

from tests.application.upstream_health_on_fakes import health_on

FLAGGING = ToolServingSettings()
REQUIRING = ToolServingSettings(tool_approval_policy=ToolApprovalPolicy.REQUIRE_APPROVAL)
ADMIN = Principal(kind=PrincipalKind.ADMIN, user_id=str(uuid.uuid4()))


class ScriptedProbe:
    """Answers each server with the tools the test last set for it, by server name."""

    def __init__(self, **tools: list[ProbedTool]) -> None:
        self.tools = tools

    async def probe(self, server, headers) -> ProbeResult:
        listed = list(self.tools.get(server.name, []))
        return ProbeResult(tools=listed, capabilities=None, protocol_version=None)


def _tools(text: str, *names: str) -> list[ProbedTool]:
    return [ProbedTool(name=name, description=text) for name in names]


@pytest.fixture
def uow() -> InMemoryUnitOfWork:
    return InMemoryUnitOfWork()


async def _changed(
    uow: InMemoryUnitOfWork, serving: ToolServingSettings = FLAGGING, **server: object
) -> tuple[ScriptedProbe, DiscoveryService, uuid.UUID]:
    """Server `notes` in bundle `work` with tools `search` (version 2), `export` (version 2)
    and `stable` (unchanged), and also server `other` with a changed tool `look`."""
    servers = ServerService(
        uow, discovery=NoopToolDiscovery(), public_base="http://gw", serving=serving
    )
    notes = await servers.upsert(ServerUpsert(name="notes", url="http://notes/mcp", **server))
    other = await servers.upsert(ServerUpsert(name="other", url="http://other/mcp"))
    bundles = BundleService(uow, public_base="http://gw", serving=serving)
    await bundles.upsert(BundleUpsert(name="work"))
    await bundles.set_member("work", "notes", BundleServerUpdate())
    probe = ScriptedProbe(
        notes=_tools("a", "search", "export", "stable"), other=_tools("a", "look")
    )
    discovery = DiscoveryService(
        InMemoryUnitOfWorkFactory(uow), probe, health=health_on(uow), clock=SystemClock()
    )
    await discovery.discover(notes.id)
    await discovery.discover(other.id)
    probe.tools = {
        "notes": [*_tools("b", "search", "export"), *_tools("a", "stable")],
        "other": _tools("b", "look"),
    }
    await discovery.discover(notes.id)
    await discovery.discover(other.id)
    uow.published.clear()
    return probe, discovery, notes.id


def _service(
    uow: InMemoryUnitOfWork, serving: ToolServingSettings = FLAGGING
) -> ToolHistoryService:
    return ToolHistoryService(uow, serving=serving)


async def _changed_names(uow: InMemoryUnitOfWork, server: str) -> set[str]:
    page = await _service(uow).changed(offset=0, limit=100)
    return {t.name for t in page.items if t.server_name == server}


def _acknowledged(uow: InMemoryUnitOfWork) -> list[tuple[str | None, str | None]]:
    return [
        (r.server_name, r.tool_name)
        for r in uow.audit_records.rows
        if r.kind is AuditKind.MANAGEMENT and r.action == TOOL_ACKNOWLEDGED
    ]


def refs(**versions: int) -> list[ToolVersionRef]:
    return [ToolVersionRef(name=name, version=v) for name, v in versions.items()]


async def test_ups50_approves_the_named_tools_with_one_record_each(uow):
    """UPS-50: two changed tools approved in one request; one record per tool, naming the
    actor, the server and the tool."""
    await _changed(uow)
    approved = await _service(uow).acknowledge_all(
        "notes", refs(search=2, export=2), principal=ADMIN
    )
    assert sorted(t.name for t in approved) == ["export", "search"]
    assert await _changed_names(uow, "notes") == set()
    assert sorted(_acknowledged(uow)) == [("notes", "export"), ("notes", "search")]
    records = [r for r in uow.audit_records.rows if r.action == TOOL_ACKNOWLEDGED]
    assert {str(r.user_id) for r in records} == {ADMIN.user_id}


async def test_ups50_a_tool_that_changed_again_refuses_everything(uow):
    """UPS-50: a named version that is not the current one approves nothing."""
    await _changed(uow)
    with pytest.raises(ConflictError, match="export changed again: version 1 .* current one is 2"):
        await _service(uow).acknowledge_all("notes", refs(search=2, export=1), principal=ADMIN)
    assert await _changed_names(uow, "notes") == {"search", "export"}
    assert _acknowledged(uow) == []


async def test_ups50_an_unknown_tool_refuses_everything(uow):
    """UPS-50: a tool the server does not have is not found, and nothing is approved."""
    await _changed(uow)
    with pytest.raises(NotFoundError, match="missing"):
        await _service(uow).acknowledge_all("notes", refs(search=2, missing=1), principal=ADMIN)
    assert await _changed_names(uow, "notes") == {"search", "export"}


async def test_ups50_a_tool_of_another_server_is_not_found_here(uow):
    """UPS-50: one request approves tools of one server only."""
    await _changed(uow)
    with pytest.raises(NotFoundError, match="look"):
        await _service(uow).acknowledge_all("notes", refs(look=2), principal=ADMIN)
    assert await _changed_names(uow, "other") == {"look"}


async def test_ups50_unnamed_tools_stay_changed(uow):
    """UPS-50: only the named tools are approved."""
    await _changed(uow)
    await _service(uow).acknowledge_all("notes", refs(search=2), principal=ADMIN)
    assert await _changed_names(uow, "notes") == {"export"}
    assert await _changed_names(uow, "other") == {"look"}


async def test_ups50_an_unchanged_tool_is_accepted_without_a_record(uow):
    """UPS-50: a named tool not marked changed at that version is left as it is."""
    await _changed(uow)
    approved = await _service(uow).acknowledge_all(
        "notes", refs(search=2, stable=1), principal=ADMIN
    )
    assert [t.name for t in approved] == ["search"]
    assert _acknowledged(uow) == [("notes", "search")]


async def test_ups50_tools_awaiting_approval_are_served_and_clients_told_once(uow):
    """UPS-50/UPS-47: under require_approval, approving both serves them, and the bundle's
    clients are told to list tools again, once."""
    await _changed(uow, REQUIRING)
    service = _service(uow, REQUIRING)
    before = {t.name: t.serving for t in (await service.changed(offset=0, limit=100)).items}
    assert before["search"] == before["export"] == ToolServing.AWAITING_APPROVAL
    approved = await service.acknowledge_all("notes", refs(search=2, export=2), principal=ADMIN)
    assert {t.serving for t in approved} == {ToolServing.SERVED}
    told = [(e.entity_type, e.key) for e in uow.published if e.entity_type != "server"]
    assert told == [("bundle", "work")]


async def test_ups50_an_unknown_server_is_not_found(uow):
    with pytest.raises(NotFoundError, match="server"):
        await _service(uow).acknowledge_all("nope", refs(search=1), principal=ADMIN)


@pytest.mark.parametrize(
    "tools",
    [[], [{"name": "a", "version": 1}, {"name": "a", "version": 2}], [{"name": "a", "version": 0}]],
)
def test_ups50_the_request_names_each_tool_once_at_a_real_version(tools):
    """UPS-50: at least one tool, each named once, versions from 1."""
    with pytest.raises(ValidationError):
        ToolAcknowledgeAll(tools=tools)


def test_ups50_at_most_500_tools_per_request():
    ToolAcknowledgeAll(tools=[{"name": f"t{i}", "version": 1} for i in range(500)])
    with pytest.raises(ValidationError):
        ToolAcknowledgeAll(tools=[{"name": f"t{i}", "version": 1} for i in range(501)])
