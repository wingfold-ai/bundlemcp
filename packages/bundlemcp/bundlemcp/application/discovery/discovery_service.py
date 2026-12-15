import asyncio
import uuid
from datetime import datetime

import structlog

from bundlemcp.application.contracts.persistence.invalidation_event import (
    EntityType,
    InvalidationEvent,
)
from bundlemcp.application.contracts.persistence.unit_of_work import UnitOfWork, UnitOfWorkFactory
from bundlemcp.application.contracts.upstream.upstream_probe import UpstreamProbe
from bundlemcp.application.discovery.connection_diagnoser import ConnectionDiagnoser
from bundlemcp.application.discovery.upstream_health import UpstreamHealth
from bundlemcp.application.schemas import DiscoveryResult, DiscoverySweep
from bundlemcp.application.upstream_oauth.upstream_credential_resolver import (
    UpstreamCredentialResolver,
)
from bundlemcp.domain.audit.audit_record import AuditRecord
from bundlemcp.domain.servers.connection_state import ConnectionState
from bundlemcp.domain.servers.listing_kind import ListingKind
from bundlemcp.domain.servers.mcp_server import McpServer
from bundlemcp.domain.servers.member_entry_kind import MemberEntryKind
from bundlemcp.domain.servers.member_entry_sync import sync_member_entries
from bundlemcp.domain.servers.member_listing_sync import sync_member_listing
from bundlemcp.domain.servers.probe_failure import ProbeFailure
from bundlemcp.domain.servers.probed_listing import ProbedListing
from bundlemcp.domain.servers.tool_sync import ToolSync, sync_tools
from bundlemcp.domain.servers.tool_version import KEPT_TOOL_VERSIONS
from bundlemcp.domain.shared.clock import Clock
from bundlemcp.domain.upstream_oauth.needs_connect import NeedsConnect
from bundlemcp.domain.upstream_oauth.upstream_oauth_not_configured import UpstreamOAuthNotConfigured

NOT_CONNECTED = "upstream not connected"
SERVER_NOT_FOUND = "server not found"
SWEEP_PAGE_SIZE = 100
# one hanging upstream must not hold up a sweep of every other server
PROBE_TIMEOUT_SECONDS = 60

log = structlog.get_logger(__name__)

# which list a client should read again when a member's stored listing changes
_RELISTED: dict[ListingKind, EntityType] = {
    ListingKind.PROMPTS: "bundle_prompt",
    ListingKind.RESOURCES: "bundle_resource",
    ListingKind.RESOURCE_TEMPLATES: "bundle_resource",
}


class DiscoveryService:
    """Probes one upstream MCP server and refreshes everything cached about it.

    A probe opens an MCP session and writes three things to the durable store:

    - **Tool definitions** — name, title, description, input schema and
      annotations into ``Tool``. Only a tool that is new, redefined, no longer
      listed or listed again is written, so a probe that finds nothing new
      writes no tool. A tool the upstream stops listing goes stale rather than
      being deleted: it is not served, keeps its curation, and is served again
      if it comes back. Only an explicit prune deletes it.
    - **Advertised capabilities and protocol revision** — which of tools/
      prompts/resources/completions/logging the server supports, plus its
      listChanged and subscribe flags, taken from whatever the connection
      negotiated onto ``McpServer.capabilities``, and the negotiated MCP
      revision onto ``McpServer.protocol_version``. The snapshot is what
      capability gating reads when serving; the revision tells an operator
      which era the upstream speaks.
    - **Health** — every failure and success is reported to ``UpstreamHealth``,
      which keeps the streak shared by every replica and flips the server to
      error once it reaches ``server_error_attempts``.
    - **Connection state** — every probe records what it found out, classified
      from the upstream's HTTP response: ready, a refusal that names OAuth, a
      refusal that wants some other credential, a URL that is not MCP, an
      unreachable host. Unlike health it is updated on every probe.

    - **Prompt, resource and resource-template listings** — when advertised,
      each listing is stored in full as ``MemberListing``, which is what the
      list methods serve, and its prompts and resources as ``MemberEntry``
      rows for curation. A listing that changed is announced to the clients
      of the server's bundles.

    Caching all of this is what lets bundles stay curatable and servable while
    an upstream is unreachable.

    Discoveries of one server never overlap, on one replica or across several:
    each holds the server's lock for its whole transaction, so a second one
    (a refresh right after the probe a save scheduled, say) waits and then
    compares against what the first stored. Different servers run in parallel.

    A discovery writes only what it found out onto the server as it is stored
    when the probe answers, never the copy it read before probing: a rename or a
    configuration change saved meanwhile is kept, and a server deleted meanwhile
    is not stored again, nor is anything cached for it.

    A server behind upstream OAuth is probed with a connected account's token.
    Until an account is connected there is nothing to probe with; that is
    reported but not counted as a failure, because the upstream has not failed.
    When the tool set changes, every bundle the server belongs to is
    invalidated, which tells clients watching those bundles to list again.
    """

    def __init__(
        self,
        units: UnitOfWorkFactory,
        probe: UpstreamProbe,
        *,
        health: UpstreamHealth,
        clock: Clock,
        credentials: UpstreamCredentialResolver | None = None,
        diagnoser: ConnectionDiagnoser | None = None,
    ) -> None:
        self._units = units
        self._probe = probe
        self._health = health
        self._clock = clock
        self._credentials = credentials
        self._diagnoser = diagnoser or ConnectionDiagnoser(None)
        self._tasks: set[asyncio.Task] = set()

    async def schedule_probe(self, server_id: uuid.UUID, *, announce: bool = False) -> None:
        """Best-effort background probe; never blocks the caller."""
        task = asyncio.create_task(self._probe_quietly(server_id, announce=announce))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def _probe_quietly(self, server_id: uuid.UUID, *, announce: bool) -> None:
        try:
            await self.discover(server_id, announce=announce)
        except Exception:  # pragma: no cover - defensive
            log.warning("discovery.probe_failed", server_id=str(server_id), exc_info=True)

    async def discover(
        self,
        server_id: uuid.UUID,
        *,
        announce: bool = False,
        prune: bool = False,
        relisted: EntityType | None = None,
    ) -> DiscoveryResult:
        """Probe now and report how many tools were seen and how many changed.

        ``announce`` invalidates the server's bundles even when no tool changed,
        for a change the tool cache does not see, such as a user connecting the
        account that decides which tools they are offered. ``prune`` deletes the
        server's stale tools and their curation in every bundle, only once the
        probe has succeeded. ``relisted`` names a list the server said changed,
        announced once the probe succeeds even when the stored listing did not
        change, since the server may list differently for its other callers.
        """
        async with self._units.open() as uow:
            # another discovery of this server, on any replica, finishes before this one
            # reads anything, so both never store the same new tools
            await uow.lock_server(server_id)
            server = await uow.servers.get(server_id)
            if server is None:
                return DiscoveryResult(error=SERVER_NOT_FOUND)
            try:
                headers = await self._headers(server)
            except NeedsConnect, UpstreamOAuthNotConfigured:
                # nothing to probe with yet, which is not an upstream failure
                server.connection_state = ConnectionState.ACCOUNT_REQUIRED
                if not await self._observe(uow, server):
                    return self._gone(server)
                if announce:
                    await self._announce(uow, server)
                await uow.commit()
                return DiscoveryResult(
                    error=NOT_CONNECTED, connection_state=ConnectionState.ACCOUNT_REQUIRED
                )
            try:
                async with asyncio.timeout(PROBE_TIMEOUT_SECONDS):
                    seen = await self._probe.probe(server, headers)
            except TimeoutError:
                return await self._record_failure(
                    uow,
                    server,
                    f"no answer within {PROBE_TIMEOUT_SECONDS}s",
                    ConnectionState.UNREACHABLE,
                )
            except ProbeFailure as failure:
                return await self._record_failure(
                    uow, server, str(failure), await self._state_of(server, failure)
                )
            except Exception as exc:
                return await self._record_failure(uow, server, str(exc), ConnectionState.ERROR)

            # snapshot the upstream's advertised capabilities for capability aggregation,
            # and the revision negotiated with it.
            if seen.capabilities is not None:
                server.capabilities = seen.capabilities
            server.protocol_version = seen.protocol_version
            server.connection_state = ConnectionState.READY
            now = self._clock.now()
            first_discovery = server.last_discovered_at is None
            server.last_discovered_at = now
            health_before = server.health_status
            await self._health.apply_success(server)  # self-heal
            # before anything is cached for the server, so nothing is cached for a deleted one
            if not await self._observe(uow, server):
                return self._gone(server)

            existing = {t.name: t for t in await uow.tools.for_server(server.id)}
            sync = sync_tools(server.id, existing, seen.tools, now, first_discovery=first_discovery)
            await self._stage_tools(uow, server, sync)
            for kind, entries in (
                (MemberEntryKind.PROMPT, seen.prompts),
                (MemberEntryKind.RESOURCE, seen.resources),
            ):
                if entries is None:
                    continue  # not advertised, or the listing failed: the cache stays as it is
                cached = {e.key: e for e in await uow.member_entries.for_server(server.id, kind)}
                for row in sync_member_entries(server.id, kind, cached, entries, now):
                    uow.member_entries.add(row)
            changed_lists = await self._store_listings(uow, server, seen.listings, now)
            if relisted is not None:
                changed_lists.add(relisted)
            pruned = await self._prune(uow, server) if prune else 0
            await self._health.announce_suspension(uow, server, health_before)
            if sync.changed or pruned or announce:
                await self._announce(uow, server)  # clients re-list the bundle
            for entity_type in sorted(changed_lists):
                await self._announce(uow, server, entity_type, enabled_only=True)
            await uow.commit()
            return DiscoveryResult(
                discovered=len(seen.tools),
                changed=sync.changed,
                pruned=pruned,
                connection_state=ConnectionState.READY,
            )

    async def discover_all(self) -> DiscoverySweep:
        """Probe every registered server, one after another.

        A server whose probe fails, or raises, is counted and skipped; the rest
        are still probed. A server not yet connected through upstream OAuth has
        nothing to probe with and is not counted as failed.
        """
        sweep = DiscoverySweep()
        for server_id in await self._server_ids():
            try:
                result = await self.discover(server_id)
            except Exception:
                log.warning("discovery.sweep_probe_failed", server_id=str(server_id), exc_info=True)
                sweep.failed += 1
            else:
                if result.error is not None and result.error != NOT_CONNECTED:
                    sweep.failed += 1
                sweep.changed += result.changed
            sweep.servers += 1
        return sweep

    async def _server_ids(self) -> list[uuid.UUID]:
        ids: list[uuid.UUID] = []
        async with self._units.open() as uow:
            while True:
                page = await uow.servers.page(offset=len(ids), limit=SWEEP_PAGE_SIZE)
                ids.extend(server.id for server in page.items)
                if not page.items or len(ids) >= page.total:
                    return ids

    async def _headers(self, server: McpServer) -> dict[str, str]:
        if self._credentials is None:
            return {}
        return await self._credentials.discovery_headers(server)

    @staticmethod
    async def _stage_tools(uow: UnitOfWork, server: McpServer, sync: ToolSync) -> None:
        """Write the changed tools, their new versions, and one audit record per change."""
        for staged in sync.staged:
            uow.tools.add(staged.tool)
            if staged.version is not None:
                uow.tool_versions.add(staged.version)
            if staged.changes:
                uow.audit_records.add(
                    AuditRecord.tool_change(
                        server.name,
                        staged.tool.name,
                        version=staged.tool.version,
                        changes=list(staged.changes),
                    )
                )
                log.warning(
                    "discovery.tool_changed",
                    server=server.name,
                    tool=staged.tool.name,
                    version=staged.tool.version,
                    changes=list(staged.changes),
                )
        for staged in sync.staged:
            if staged.version is not None and staged.version.version > KEPT_TOOL_VERSIONS:
                await uow.tool_versions.keep_newest(staged.tool.id, KEPT_TOOL_VERSIONS)

    @staticmethod
    async def _prune(uow: UnitOfWork, server: McpServer) -> int:
        """Delete the server's stale tools and every bundle's curation of them."""
        stale = [tool for tool in await uow.tools.for_server(server.id) if tool.is_stale]
        await uow.curations.delete_for_tools([tool.id for tool in stale])
        await uow.tool_versions.delete_for_tools([tool.id for tool in stale])
        for tool in stale:
            await uow.tools.delete(tool)
        if stale:
            log.info("discovery.pruned", server=server.name, tools=len(stale))
        return len(stale)

    @staticmethod
    async def _store_listings(
        uow: UnitOfWork, server: McpServer, probed: list[ProbedListing], now: datetime
    ) -> set[EntityType]:
        """Write the listings that changed; which lists the bundles' clients should re-read.

        A kind the probe did not list keeps its stored listing.
        """
        stored = {
            listing.kind: listing for listing in await uow.member_listings.for_server(server.id)
        }
        relisted: set[EntityType] = set()
        for listing in probed:
            written = sync_member_listing(server.id, stored.get(listing.kind), listing, now)
            if written is not None:
                uow.member_listings.add(written)
                relisted.add(_RELISTED[listing.kind])
        return relisted

    @staticmethod
    async def _announce(
        uow: UnitOfWork,
        server: McpServer,
        entity_type: EntityType = "bundle",
        *,
        enabled_only: bool = False,
    ) -> None:
        """Invalidate every bundle the server belongs to, once the commit lands."""
        for membership in await uow.memberships.for_server(server.id):
            if enabled_only and not membership.enabled:
                continue
            bundle = await uow.bundles.get(membership.bundle_id)
            if bundle is not None:
                uow.invalidate(
                    InvalidationEvent(entity_type=entity_type, key=bundle.name, action="updated")
                )

    async def _state_of(self, server: McpServer, failure: ProbeFailure) -> ConnectionState:
        """The connection state a failure settles on for this server.

        A server that already sends a credential and is refused without an
        OAuth challenge has a bad credential; the OAuth chain is only followed
        for a server that sends none, so an expired key never reads as OAuth.
        """
        sends_credential = bool(server.static_headers) or server.uses_upstream_oauth
        if failure.state == ConnectionState.CREDENTIAL_REQUIRED and sends_credential:
            return failure.state
        return (await self._diagnoser.diagnose(server.url, failure)).state

    async def _record_failure(
        self, uow: UnitOfWork, server: McpServer, error: str, state: ConnectionState
    ) -> DiscoveryResult:
        health_before = server.health_status
        count = await self._health.apply_failure(server, error)
        # every failure is observable, not only the one that flips health
        log.warning(
            "discovery.failed",
            server=server.name,
            attempt=count,
            state=state.value,
            error=error[:200],
        )
        server.connection_state = state  # recorded on every probe
        if not await self._observe(uow, server):
            return self._gone(server)
        await self._health.announce_suspension(uow, server, health_before)
        await uow.commit()
        return DiscoveryResult(error=error, connection_state=state)

    @staticmethod
    async def _observe(uow: UnitOfWork, server: McpServer) -> bool:
        """Store what this discovery found out; False when the server has been deleted."""
        return await uow.servers.record_observations(server.id, server.observations)

    @staticmethod
    def _gone(server: McpServer) -> DiscoveryResult:
        """The answer for a server deleted while it was probed; nothing staged is committed."""
        log.info("discovery.server_gone", server=server.name)
        return DiscoveryResult(error=SERVER_NOT_FOUND)
