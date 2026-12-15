"""Approval, tool deactivation and suspension on the in-memory fakes: what is recorded, and
which bundles' clients are told to list again (UPS-46, UPS-47, UPS-48, UPS-49)."""

import uuid

import pytest
from bundlemcp.application.contracts.upstream.upstream_probe import ProbeResult
from bundlemcp.application.discovery.discovery_service import DiscoveryService
from bundlemcp.application.errors import InvalidInputError
from bundlemcp.application.management.bundle_service import BundleService
from bundlemcp.application.management.config_service import ConfigService
from bundlemcp.application.management.server_service import ServerService
from bundlemcp.application.management.tool_availability_service import ToolAvailabilityService
from bundlemcp.application.management.tool_history_service import ToolHistoryService
from bundlemcp.application.schemas import BundleServerUpdate, BundleUpsert, ServerUpsert
from bundlemcp.domain.access.principal import Principal
from bundlemcp.domain.access.principal_kind import PrincipalKind
from bundlemcp.domain.audit.audit_kind import AuditKind
from bundlemcp.domain.servers.health_status import HealthStatus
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

from tests.application.upstream_health_on_fakes import health_on

FLAGGING = ToolServingSettings()
REQUIRING = ToolServingSettings(tool_approval_policy=ToolApprovalPolicy.REQUIRE_APPROVAL)
ADMIN = Principal(kind=PrincipalKind.ADMIN, user_id=str(uuid.uuid4()))


class ScriptedProbe:
    """Answers with whatever tools the test last set, or fails when told to."""

    def __init__(self, *tools: ProbedTool) -> None:
        self.tools = list(tools)
        self.failing = False

    async def probe(self, server, headers) -> ProbeResult:
        if self.failing:
            raise RuntimeError("connection refused")
        return ProbeResult(tools=list(self.tools), capabilities=None, protocol_version=None)


@pytest.fixture
def uow() -> InMemoryUnitOfWork:
    return InMemoryUnitOfWork()


async def _member_of_work(
    uow: InMemoryUnitOfWork, probe: ScriptedProbe, **server: object
) -> tuple[uuid.UUID, DiscoveryService]:
    """Server `notes` in bundle `work`, discovered once; nothing published yet."""
    servers = ServerService(
        uow, discovery=NoopToolDiscovery(), public_base="http://gw", serving=FLAGGING
    )
    read = await servers.upsert(ServerUpsert(name="notes", url="http://notes/mcp", **server))
    bundles = BundleService(uow, public_base="http://gw", serving=FLAGGING)
    await bundles.upsert(BundleUpsert(name="work"))
    await bundles.set_member("work", "notes", BundleServerUpdate())
    discovery = DiscoveryService(
        InMemoryUnitOfWorkFactory(uow), probe, health=health_on(uow), clock=SystemClock()
    )
    await discovery.discover(read.id)
    uow.published.clear()
    return read.id, discovery


def _told(uow: InMemoryUnitOfWork) -> list[tuple[str, str]]:
    return [(e.entity_type, e.key) for e in uow.published if e.entity_type != "server"]


async def test_ups47_first_discovery_approves_and_a_later_tool_is_added(uow):
    """UPS-47/UPS-44: tools of the first discovery start approved; a tool listed later is an
    `added` change with an audit record, and under require_approval it awaits approval."""
    probe = ScriptedProbe(ProbedTool(name="search"))
    server_id, discovery = await _member_of_work(uow, probe)
    history = ToolHistoryService(uow, serving=REQUIRING)
    assert (await history.changed(offset=0, limit=10)).items == []

    probe.tools = [ProbedTool(name="search"), ProbedTool(name="export")]
    await discovery.discover(server_id)

    [added] = (await history.changed(offset=0, limit=10)).items
    assert (added.name, added.pending_changes, added.serving) == (
        "export",
        ["added"],
        ToolServing.AWAITING_APPROVAL,
    )
    assert [
        (r.tool_name, r.action) for r in uow.audit_records.rows if r.kind is AuditKind.TOOL_CHANGE
    ] == [("export", "added")]


async def test_ups47_approving_a_waiting_tool_tells_the_clients(uow):
    """UPS-47: approving a tool that awaited approval serves it, and the clients of its
    bundles are told to list tools again; approving under flag changes nothing served."""
    probe = ScriptedProbe(ProbedTool(name="search", description="a"))
    server_id, discovery = await _member_of_work(uow, probe)
    probe.tools = [ProbedTool(name="search", description="b")]
    await discovery.discover(server_id)
    uow.published.clear()

    read = await ToolHistoryService(uow, serving=REQUIRING).acknowledge(
        "notes", "search", principal=ADMIN
    )

    assert read.serving == ToolServing.SERVED
    assert _told(uow) == [("bundle", "work")]

    probe.tools = [ProbedTool(name="search", description="c")]
    await discovery.discover(server_id)
    uow.published.clear()
    await ToolHistoryService(uow, serving=FLAGGING).acknowledge("notes", "search", principal=ADMIN)
    assert _told(uow) == []


async def test_ups46_changing_a_servers_policy_tells_the_clients_without_probing(uow):
    """UPS-46: setting a server's policy tells its bundles' clients to list tools again and
    does not probe; leaving it out of a later write keeps it."""
    probe = ScriptedProbe(ProbedTool(name="search"))
    await _member_of_work(uow, probe)
    servers = ServerService(
        uow, discovery=NoopToolDiscovery(), public_base="http://gw", serving=FLAGGING
    )

    read = await servers.upsert(
        ServerUpsert(
            name="notes",
            url="http://notes/mcp",
            tool_approval_policy=ToolApprovalPolicy.REQUIRE_APPROVAL,
        )
    )
    assert read.tool_approval_policy == ToolApprovalPolicy.REQUIRE_APPROVAL
    assert _told(uow) == [("bundle", "work")]

    uow.published.clear()
    kept = await servers.upsert(ServerUpsert(name="notes", url="http://notes/mcp"))
    assert kept.tool_approval_policy == ToolApprovalPolicy.REQUIRE_APPROVAL
    assert _told(uow) == []

    inherit = await servers.upsert(
        ServerUpsert(name="notes", url="http://notes/mcp", tool_approval_policy=None)
    )
    assert inherit.tool_approval_policy is None
    assert _told(uow) == [("bundle", "work")]


async def test_ups46_ups49_serving_settings_tell_every_bundle(uow):
    """UPS-46/UPS-49: changing either setting tells every bundle's clients to list again;
    an unknown approval mode is refused and nothing is stored."""
    await _member_of_work(uow, ScriptedProbe(ProbedTool(name="search")))
    config = ConfigService(uow)

    await config.set("tool_approval_policy", "require_approval")
    assert _told(uow) == [("config", "tool_approval_policy"), ("bundle", "work")]

    uow.published.clear()
    await config.set("suspend_unhealthy_servers", True)
    assert _told(uow) == [
        ("config", "suspend_unhealthy_servers"),
        ("bundle", "work"),
        ("bundle_prompt", "work"),
        ("bundle_resource", "work"),
    ]

    with pytest.raises(InvalidInputError):
        await config.set("tool_approval_policy", "hold")
    assert (await config.effective())["tool_approval_policy"] == "require_approval"


async def test_ups48_deactivation_is_audited_and_independent_of_approval(uow):
    """UPS-48: deactivating and activating are audited and tell the clients; approving a
    change to a deactivated tool leaves it deactivated."""
    probe = ScriptedProbe(ProbedTool(name="search", description="a"))
    server_id, discovery = await _member_of_work(uow, probe)
    availability = ToolAvailabilityService(uow, serving=FLAGGING)

    off = await availability.deactivate("notes", "search", principal=ADMIN)
    assert off.serving == ToolServing.DEACTIVATED and off.deactivated_at is not None
    assert _told(uow) == [("bundle", "work")]

    probe.tools = [ProbedTool(name="search", description="b")]
    await discovery.discover(server_id)
    approved = await ToolHistoryService(uow, serving=FLAGGING).acknowledge(
        "notes", "search", principal=ADMIN
    )
    assert not approved.changed and approved.serving == ToolServing.DEACTIVATED

    on = await availability.activate("notes", "search", principal=ADMIN)
    assert on.serving == ToolServing.SERVED and on.deactivated_at is None
    records = [
        (r.action, r.server_name, r.tool_name, str(r.user_id))
        for r in uow.audit_records.rows
        if r.action in ("tool.deactivated", "tool.activated")
    ]
    assert records == [
        ("tool.deactivated", "notes", "search", ADMIN.user_id),
        ("tool.activated", "notes", "search", ADMIN.user_id),
    ]


async def test_ups49_health_moving_to_and_from_error_tells_the_clients(uow):
    """UPS-49: with suspension on, a server reaching error and its next successful probe
    each tell its bundles' clients to list tools, prompts and resources again."""
    await ConfigService(uow).set("suspend_unhealthy_servers", True)
    probe = ScriptedProbe(ProbedTool(name="search"))
    server_id, discovery = await _member_of_work(uow, probe)

    probe.failing = True
    for _ in range(3):
        await discovery.discover(server_id)
    assert (await uow.servers.get(server_id)).health_status == HealthStatus.ERROR
    every_list = [("bundle", "work"), ("bundle_prompt", "work"), ("bundle_resource", "work")]
    assert _told(uow) == every_list

    uow.published.clear()
    probe.failing = False
    await discovery.discover(server_id)
    assert _told(uow) == every_list


async def test_ups49_health_changes_tell_nobody_when_suspension_is_off(uow):
    """UPS-49: off by default, so reaching error changes nothing clients are served."""
    probe = ScriptedProbe(ProbedTool(name="search"))
    server_id, discovery = await _member_of_work(uow, probe)
    probe.failing = True
    for _ in range(3):
        await discovery.discover(server_id)
    assert (await uow.servers.get(server_id)).health_status == HealthStatus.ERROR
    assert _told(uow) == []
