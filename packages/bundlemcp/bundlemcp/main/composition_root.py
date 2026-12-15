"""The composition root: where the app's object graph is wired.

`CompositionRoot` acquires the process-wide collaborators in order, publishes
them as one container on `app.state`, and releases them in reverse on the way
out. It is the one module allowed to name concrete implementations; everything
downstream receives what it needs rather than reaching for it.
"""

import logging
import socket
from collections.abc import Awaitable, Callable
from contextlib import AsyncExitStack
from typing import Any

import structlog
from fastapi import FastAPI
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncEngine

from bundlemcp.api.http.auth_failure_guard import AuthFailureGuard
from bundlemcp.api.jobs.audit_purger import AuditPurger
from bundlemcp.api.jobs.invocation_sweep_job import InvocationSweepJob
from bundlemcp.api.jobs.secret_reencryption_job import SecretReencryptionJob
from bundlemcp.api.jobs.session_sweep_job import SessionSweepJob
from bundlemcp.api.jobs.token_purger import TokenPurger
from bundlemcp.api.jobs.tool_refresher import ToolRefresher
from bundlemcp.api.mcp.protocol.sse import KEEPALIVE_SECONDS
from bundlemcp.api.oauth.browser_state.browser_state_ttl import BROWSER_STATE_TTL
from bundlemcp.api.oauth.browser_state.oidc_login_state import OidcLoginState
from bundlemcp.api.oauth.browser_state.upstream_connect_state import UpstreamConnectState
from bundlemcp.api.oauth.pages.auth_pages import auth_pages
from bundlemcp.application.bootstrap import BootstrapRunner
from bundlemcp.application.contracts.identity.oidc_provider import OidcProvider
from bundlemcp.application.contracts.observability.call_tracer import CallTracer
from bundlemcp.application.contracts.persistence.invalidation_event import InvalidationEvent
from bundlemcp.application.contracts.secret_cipher import SecretCipher
from bundlemcp.application.contracts.upstream.member_notification import (
    MemberListChanged,
    MemberLogMessage,
    MemberResourceUpdated,
)
from bundlemcp.application.contracts.upstream.upstream_client_factory import UpstreamClientFactory
from bundlemcp.application.contracts.upstream.upstream_notification_sink import (
    UpstreamNotificationSink,
)
from bundlemcp.application.contracts.upstream.upstream_session_pool import UpstreamSessionPool
from bundlemcp.application.delegation.delegated_token_issuer import DelegatedTokenIssuer
from bundlemcp.application.discovery.connection_diagnoser import ConnectionDiagnoser
from bundlemcp.application.discovery.discovery_service import DiscoveryService
from bundlemcp.application.discovery.upstream_health import UpstreamHealth
from bundlemcp.application.management.api_key_service import ApiKeyService
from bundlemcp.application.management.audit_retention_service import AuditRetentionService
from bundlemcp.application.metering.invocation_sweeper import InvocationSweeper
from bundlemcp.application.metering.metering_hook import MeteringHook
from bundlemcp.application.oauth_server import (
    AuthorizationCodeGrant,
    ClientMetadataFetcher,
    ClientSourceFactory,
    MetadataDocumentClientSource,
    PendingAuthorization,
    RefreshTokenGrant,
    RegisteredClientSource,
)
from bundlemcp.application.serving.list_changed_notifier import ListChangedNotifier
from bundlemcp.application.serving.member_notifications.member_list_change_handler import (
    MemberListChangeHandler,
)
from bundlemcp.application.serving.member_notifications.member_log_message_handler import (
    MemberLogMessageHandler,
)
from bundlemcp.application.serving.member_notifications.member_notification_router import (
    MemberNotificationRouter,
)
from bundlemcp.application.serving.member_notifications.member_resource_update_handler import (
    MemberResourceUpdateHandler,
)
from bundlemcp.application.serving.replica_drain import ReplicaDrain
from bundlemcp.application.serving.runtime_config import RuntimeConfig
from bundlemcp.application.sessions.expired_session_release import ExpiredSessionRelease
from bundlemcp.application.sessions.session_sweeper import SessionSweeper
from bundlemcp.application.settings.settings import Settings
from bundlemcp.application.upstream_oauth.secret_reencryption import SecretReencryption
from bundlemcp.application.upstream_oauth.upstream_credential_resolver import (
    UpstreamCredentialResolver,
)
from bundlemcp.application.upstream_oauth.upstream_token_service import UpstreamTokenService
from bundlemcp.domain.endpoints.profiles.profile_catalog import ProfileCatalog
from bundlemcp.domain.oauth.redirect_uri_allow_list import RedirectUriAllowList
from bundlemcp.domain.oauth.registration_policy import RegistrationPolicy
from bundlemcp.domain.shared.os_secret_generator import OsSecretGenerator
from bundlemcp.domain.shared.secret_generator import SecretGenerator
from bundlemcp.domain.shared.sha256_secret_hasher import Sha256SecretHasher
from bundlemcp.domain.shared.system_clock import SystemClock
from bundlemcp.infrastructure.config.live_log_handler import LiveLogHandler
from bundlemcp.infrastructure.crypto.token_cipher import token_cipher
from bundlemcp.infrastructure.fastmcp.client_factory import default_client_factory
from bundlemcp.infrastructure.fastmcp.fastmcp_inspector_connector import FastMcpInspectorConnector
from bundlemcp.infrastructure.fastmcp.in_process_endpoint_clients import InProcessEndpointClients
from bundlemcp.infrastructure.fastmcp.per_call_upstream_sessions import PerCallUpstreamSessions
from bundlemcp.infrastructure.fastmcp.pooled_upstream_sessions import (
    PooledUpstreamSessions,
    PoolLimits,
)
from bundlemcp.infrastructure.fastmcp.upstream_probe import FastMcpUpstreamProbe
from bundlemcp.infrastructure.httpx.client_metadata_fetcher import HttpxClientMetadataFetcher
from bundlemcp.infrastructure.httpx.upstream_oauth_provider import HttpxUpstreamProvider
from bundlemcp.infrastructure.inprocess.stream_registry import InProcessStreamRegistry
from bundlemcp.infrastructure.memory.no_upstream_connections import NoUpstreamConnections
from bundlemcp.infrastructure.memory.noop_call_tracer import NoopCallTracer
from bundlemcp.infrastructure.metering.hook_loader import load_metering_hook
from bundlemcp.infrastructure.metering.http_metering_hook import HttpMeteringHook
from bundlemcp.infrastructure.oidc.build_provider import build_provider
from bundlemcp.infrastructure.postgres.audit_writer import QueuedAuditWriter
from bundlemcp.infrastructure.postgres.engine import create_engine, session_factory
from bundlemcp.infrastructure.postgres.shipped_migrations import ShippedMigrations
from bundlemcp.infrastructure.postgres.sqlalchemy_unit_of_work import SqlAlchemyUnitOfWorkFactory
from bundlemcp.infrastructure.prometheus.prometheus_metrics import PrometheusMetrics
from bundlemcp.infrastructure.readiness.store_health import StoreHealth
from bundlemcp.infrastructure.readiness.store_readiness_probe import StoreReadinessProbe
from bundlemcp.infrastructure.valkey.admin_session_store import AdminSessionStore
from bundlemcp.infrastructure.valkey.auth_failure_limiter import ValkeyAuthFailureLimiter
from bundlemcp.infrastructure.valkey.client import create_redis
from bundlemcp.infrastructure.valkey.delegated_token_store import ValkeyDelegatedTokenStore
from bundlemcp.infrastructure.valkey.failure_streak_store import ValkeyFailureStreak
from bundlemcp.infrastructure.valkey.invalidation_subscriber import InvalidationSubscriber
from bundlemcp.infrastructure.valkey.live_log_buffer import ValkeyLiveLogBuffer
from bundlemcp.infrastructure.valkey.live_log_publisher import LiveLogPublisher
from bundlemcp.infrastructure.valkey.paused_invocations import ValkeyPausedInvocations
from bundlemcp.infrastructure.valkey.rate_limiter import ValkeyRateLimiter
from bundlemcp.infrastructure.valkey.refresh_lock import ValkeyRefreshLock
from bundlemcp.infrastructure.valkey.resource_subscription_index import (
    ValkeyResourceSubscriptionIndex,
)
from bundlemcp.infrastructure.valkey.session_store import ValkeySessionStore
from bundlemcp.infrastructure.valkey.signal_bus import ValkeySignalBus
from bundlemcp.infrastructure.valkey.stream_presence_store import ValkeyStreamPresence
from bundlemcp.infrastructure.valkey.valkey_single_use_state import ValkeySingleUseState
from bundlemcp.main.background_job import BackgroundJob
from bundlemcp.main.composition_overrides import CompositionOverrides
from bundlemcp.main.container import AppContainer
from bundlemcp.main.mcp_gateway_assembly import McpGatewayAssembly

log = structlog.get_logger(__name__)

# Where the gateway publishes its own client metadata document for upstreams.
UPSTREAM_CLIENT_DOCUMENT_PATH = "/oauth/upstream/client.json"

# Key layouts of the browser-state records parked in the live store (OAuth server, upstream OAuth).
PENDING_CONSENT_PREFIX = "bmcp:pendingconsent"
OIDC_STATE_PREFIX = "bmcp:oidcstate"
CONNECT_STATE_PREFIX = "bmcp:upstream-connect"


class CompositionRoot:
    """Owns the app's startup sequence and everything it acquires.

    Each step registers its own teardown on a stack this object owns, so entry
    and exit stay symmetric: the stack unwinds in reverse acquisition order, and
    a failure partway through startup releases exactly what was acquired so far.
    """

    def __init__(
        self,
        app: FastAPI,
        settings: Settings,
        overrides: CompositionOverrides,
        tracing: Any = None,
    ) -> None:
        # Starlette builds app.state once and never rebinds it, so holding the
        # reference here saves every method from reaching through the app.
        # tracing is None unless an OpenTelemetry exporter is configured.
        self._state = app.state
        self._app = app  # serves the inspector's requests to the gateway's own endpoints
        self._settings = settings
        self._overrides = overrides
        self._tracing = tracing
        self._stack = AsyncExitStack()

    async def __aenter__(self) -> CompositionRoot:
        try:
            self._state.container = await self._compose()
        except BaseException:
            # __aexit__ never runs for a failed __aenter__, so unwind here.
            await self._stack.aclose()
            raise
        return self

    async def __aexit__(self, *exc_info: object) -> None:
        await self._stack.aclose()

    async def _compose(self) -> AppContainer:
        """The build sequence, in dependency order.

        Deliberately private: composing without the surrounding ``async with``
        would acquire resources nothing is obliged to release.
        """
        settings = self._settings
        overrides = self._overrides
        # first, before any store is opened: a broken page template stops the start here
        pages = auth_pages(settings)
        pages.verify()
        clock = overrides.clock or SystemClock()
        hasher = Sha256SecretHasher()
        generator = overrides.secret_generator or OsSecretGenerator()

        engine = self._open_engine()
        tracer = self._call_tracer(engine)
        sessions = session_factory(engine)
        redis = self._open_redis()
        cipher = self._build_cipher()
        units = SqlAlchemyUnitOfWorkFactory(sessions, redis, cipher=cipher)

        runtime_config = RuntimeConfig(units, cache_disabled=settings.config_cache_disabled)
        client_factory = overrides.client_factory or default_client_factory(
            settings, lambda: runtime_config.snapshot.max_upstream_response_bytes
        )

        upstream_oauth = overrides.upstream_oidc_provider or HttpxUpstreamProvider(settings)
        upstream_tokens = (
            UpstreamTokenService(
                units,
                cipher,
                ValkeyRefreshLock(redis),
                upstream_oauth,
                clock=clock,
                metadata_document_url=self._client_document_url(),
            )
            if cipher is not None
            else None
        )
        delegated_tokens = DelegatedTokenIssuer(
            ValkeyDelegatedTokenStore(redis), clock=clock, generator=generator, hasher=hasher
        )
        upstream_probe = FastMcpUpstreamProbe(client_factory)
        credentials = UpstreamCredentialResolver(
            upstream_tokens, settings.public_base, delegated=delegated_tokens
        )
        diagnoser = ConnectionDiagnoser(upstream_oauth)
        # upstream-OAuth servers are probed with a connected account's token
        # one failure streak per upstream, shared by every replica
        upstream_health = UpstreamHealth(units, ValkeyFailureStreak(redis), runtime_config)
        discovery = DiscoveryService(
            units,
            upstream_probe,
            health=upstream_health,
            clock=clock,
            credentials=credentials,
            diagnoser=diagnoser,
        )

        registry = InProcessStreamRegistry()
        # the gauges read the stream registry and the audit queue at scrape time
        prometheus = PrometheusMetrics(
            open_streams=lambda: len(registry.broadcast_streams()),
            store_health=StoreHealth(sessions, redis).check,
        )
        metrics = overrides.metrics or prometheus  # metric seam

        audit = QueuedAuditWriter(sessions, metrics)
        # the writer records into the metrics, so its queue is attached once it exists
        prometheus.observe_audit_queue(lambda: audit.queue_depth)
        await audit.start()
        self._stack.push_async_callback(audit.stop)

        # every replica's events reach the live log view through one capped stream
        live_log_buffer = overrides.live_log_buffer or ValkeyLiveLogBuffer(redis)
        live_log_handler = LiveLogHandler(settings.live_log_level, replica=socket.gethostname())
        logging.getLogger().addHandler(live_log_handler)
        self._stack.callback(logging.getLogger().removeHandler, live_log_handler)
        live_log_publisher = LiveLogPublisher(live_log_handler, live_log_buffer)
        live_log_publisher.start()
        self._stack.push_async_callback(live_log_publisher.stop)

        drain = ReplicaDrain(registry, settings.shutdown_drain_seconds)
        self._stack.callback(drain.stop)
        signals = ValkeySignalBus(redis, registry)
        await signals.start()
        self._stack.push_async_callback(signals.stop)
        session_store = ValkeySessionStore(redis, clock=clock)
        resource_subscriptions = ValkeyResourceSubscriptionIndex(redis)
        upstream_sessions = self._upstream_sessions(
            client_factory,
            runtime_config,
            MemberNotificationRouter(
                {
                    MemberListChanged: MemberListChangeHandler(
                        units, discovery, ValkeyRefreshLock(redis)
                    ),
                    MemberResourceUpdated: MemberResourceUpdateHandler(
                        resource_subscriptions, signals
                    ),
                    MemberLogMessage: MemberLogMessageHandler(session_store, signals),
                }
            ),
        )

        profiles = overrides.profiles or ProfileCatalog.builtin()
        auth_failure_limiter = overrides.auth_failure_limiter or ValkeyAuthFailureLimiter(
            redis,
            limit=settings.auth_failure_limit,
            window=settings.auth_failure_window,
            metrics=metrics,
        )
        auth_failure_guard = AuthFailureGuard(auth_failure_limiter, settings)
        rate_limiter = overrides.rate_limiter or ValkeyRateLimiter(
            redis, on_fail_open=metrics.traffic_limiter_failed_open
        )
        metering = self._metering_hook()
        paused_invocations = ValkeyPausedInvocations(redis, clock=clock)
        mcp_router = McpGatewayAssembly(
            settings=settings,
            unit_of_work_factory=units,
            sessions=session_store,
            registry=registry,
            drain=drain,
            # a holder is believed for three missed keep-alives at most
            presence=ValkeyStreamPresence(redis, hold_seconds=3 * KEEPALIVE_SECONDS),
            signals=signals,
            metering=metering,
            paused_invocations=paused_invocations,
            audit=audit,
            upstream_sessions=upstream_sessions,
            resource_subscriptions=resource_subscriptions,
            runtime_config=runtime_config,
            upstream_health=upstream_health,
            tracer=tracer,
            upstream_tokens=upstream_tokens,
            delegated_tokens=delegated_tokens,
            state_cipher=cipher,
            rate_limiter=rate_limiter,
            auth_failures=auth_failure_guard,
            metrics=metrics,
            profiles=profiles,
            clock=clock,
            secret_hasher=hasher,
        ).build()

        await self._ensure_initial_service_key(units, hasher, generator)
        await BootstrapRunner(  # the management spec
            units,
            discovery,
            cipher=cipher,
            connections=upstream_tokens or NoUpstreamConnections(),
            profiles=profiles,
            public_base=settings.public_base,
            serving=(await runtime_config.settings()).tool_serving,
            hasher=hasher,
            generator=generator,
        ).run(settings)
        await self._warn_of_plaintext_static_headers(units, keyless=cipher is None)

        subscriber = InvalidationSubscriber(redis)  # one subscriber per replica
        await runtime_config.refresh()  # the snapshot holds stored values before serving
        # a gap only drops the cache: the next config read reloads it, snapshot included,
        # without a load racing the requests that are already being served
        subscriber.on_reconnect_flush(runtime_config.flush)
        # a gap may have hidden a server change, so no pooled transport is trusted after one
        subscriber.on_reconnect_flush(upstream_sessions.invalidate_all)
        subscriber.on_event(self._server_change(upstream_sessions))
        subscriber.on_event(self._config_refresh(runtime_config))
        subscriber.on_event(ListChangedNotifier(registry).on_invalidation)
        await subscriber.start()
        self._stack.push_async_callback(subscriber.stop)
        self._stack.callback(registry.close_streams)  # streams end with a result

        self._run(TokenPurger(units, clock))  # expired grants must not linger
        self._start_tool_refresher(discovery, redis)
        self._start_secret_reencryption(cipher, units, redis)
        # an invocation abandoned while waiting for client input still hears how it ended
        self._run(
            InvocationSweepJob(
                InvocationSweeper(paused_invocations, metering, clock), ValkeyRefreshLock(redis)
            )
        )
        # a session idle past session_lifetime is removed on one replica per interval
        self._run(
            SessionSweepJob(
                SessionSweeper(
                    session_store,
                    runtime_config,
                    clock,
                    ExpiredSessionRelease(units, upstream_sessions, resource_subscriptions),
                ),
                ValkeyRefreshLock(redis),
            )
        )
        # audit records past audit_retention_days are deleted on one replica per interval
        self._run(
            AuditPurger(
                AuditRetentionService(units, clock), runtime_config, ValkeyRefreshLock(redis)
            )
        )

        client_metadata = overrides.client_metadata_fetcher or HttpxClientMetadataFetcher(
            settings, redis
        )
        registration_policy = self._registration_policy()

        return AppContainer(
            settings=settings,
            clock=clock,
            secret_hasher=hasher,
            secret_generator=generator,
            engine=engine,
            session_factory=sessions,
            redis=redis,
            unit_of_work_factory=units,
            discovery=discovery,
            upstream_probe=upstream_probe,
            connection_diagnoser=diagnoser,
            upstream_credentials=credentials,
            inspector_connector=FastMcpInspectorConnector(client_factory),
            endpoint_clients=InProcessEndpointClients(self._app, public_base=settings.public_base),
            delegated_tokens=delegated_tokens,
            audit=audit,
            live_log_buffer=live_log_buffer,
            runtime_config=runtime_config,
            metrics=metrics,
            metrics_exposition=prometheus,
            profiles=profiles,
            rate_limiter=rate_limiter,
            auth_failure_limiter=auth_failure_limiter,
            auth_failure_guard=auth_failure_guard,
            token_cipher=cipher,
            upstream_tokens=upstream_tokens,
            upstream_connections=upstream_tokens or NoUpstreamConnections(),
            admin_sessions=AdminSessionStore(redis, max_age=settings.admin_session_lifetime),
            readiness=StoreReadinessProbe(sessions, redis, ShippedMigrations.read()),
            drain=drain,
            pending_authorizations=ValkeySingleUseState(
                redis,
                prefix=PENDING_CONSENT_PREFIX,
                ttl_seconds=BROWSER_STATE_TTL,
                model=PendingAuthorization,
            ),
            oidc_login_states=ValkeySingleUseState(
                redis, prefix=OIDC_STATE_PREFIX, ttl_seconds=BROWSER_STATE_TTL, model=OidcLoginState
            ),
            connect_states=ValkeySingleUseState(
                redis,
                prefix=CONNECT_STATE_PREFIX,
                ttl_seconds=BROWSER_STATE_TTL,
                model=UpstreamConnectState,
            ),
            oidc_provider=self._start_oidc_provider(),
            auth_pages=pages,
            invalidation=subscriber,
            mcp_router=mcp_router,
            client_metadata=client_metadata,
            # the grants this server serves, and how clients identify
            token_grants=(AuthorizationCodeGrant, RefreshTokenGrant),
            client_sources=self._client_sources(client_metadata, registration_policy),
            registration_policy=registration_policy,
        )

    def _run(self, job: BackgroundJob) -> None:
        """Start a job, and stop it at exactly this point of the teardown."""
        job.start()
        self._stack.callback(job.stop)

    def _open_engine(self) -> AsyncEngine:
        """The database engine; one the overrides supply is disposed of by its owner."""
        if self._overrides.engine is not None:
            return self._overrides.engine
        engine = create_engine(self._settings.database_url)
        self._stack.push_async_callback(engine.dispose)
        return engine

    def _call_tracer(self, engine: AsyncEngine) -> CallTracer:
        """The tracer of upstream calls, with the stores instrumented when tracing is on."""
        if self._tracing is None:
            return NoopCallTracer()
        self._tracing.instrument_stores(engine)
        self._stack.callback(self._tracing.shutdown)
        return self._tracing.call_tracer

    def _open_redis(self) -> Redis:
        """The Valkey client; one the overrides supply is closed by its owner."""
        if self._overrides.redis is not None:
            return self._overrides.redis
        redis = create_redis(self._settings.redis_url)
        self._stack.push_async_callback(redis.aclose)
        return redis

    def _upstream_sessions(
        self,
        client_factory: UpstreamClientFactory,
        runtime_config: RuntimeConfig,
        notifications: UpstreamNotificationSink,
    ) -> UpstreamSessionPool:
        """Pooled upstream sessions, or one connection per call when pooling is off."""
        upstream_sessions: PooledUpstreamSessions | PerCallUpstreamSessions
        if self._settings.upstream_pooling_enabled:
            upstream_sessions = PooledUpstreamSessions(
                client_factory,
                lambda: PoolLimits(
                    total=runtime_config.snapshot.upstream_sessions_max,
                    per_server=runtime_config.snapshot.upstream_sessions_per_server_max,
                    idle_timeout=runtime_config.snapshot.upstream_session_idle_timeout,
                ),
                notifications,
            )
            upstream_sessions.start()
        else:
            upstream_sessions = PerCallUpstreamSessions(client_factory)
        self._stack.push_async_callback(upstream_sessions.close)
        return upstream_sessions

    def _metering_hook(self) -> MeteringHook:
        """The metering hook; the HTTP one holds a client that is closed at shutdown."""
        metering = self._overrides.metering_hook or load_metering_hook(self._settings)
        if isinstance(metering, HttpMeteringHook):
            self._stack.push_async_callback(metering.aclose)
        return metering

    def _start_tool_refresher(self, discovery: DiscoveryService, redis: Redis) -> None:
        """Refresh every server's tools periodically; an interval of 0 disables it."""
        if self._settings.discovery_refresh_interval:
            self._run(
                ToolRefresher(
                    discovery, ValkeyRefreshLock(redis), self._settings.discovery_refresh_interval
                )
            )

    def _start_secret_reencryption(
        self, cipher: SecretCipher | None, units: SqlAlchemyUnitOfWorkFactory, redis: Redis
    ) -> None:
        """Move stored secrets onto the current key, so a rotated key can be dropped.

        Without keys there is nothing to move, and an interval of 0 disables it.
        """
        if cipher is not None and self._settings.token_reencryption_interval:
            self._run(
                SecretReencryptionJob(
                    SecretReencryption(units, cipher),
                    ValkeyRefreshLock(redis),
                    self._settings.token_reencryption_interval,
                )
            )

    def _client_sources(
        self, client_metadata: ClientMetadataFetcher, registration_policy: RegistrationPolicy
    ) -> tuple[ClientSourceFactory, ...]:
        """How clients identify: registered ids always, metadata-document URLs when enabled.

        Leaving the metadata-document source out, rather than guarding inside it,
        makes an https client id fall through to "unknown client" before any fetch.
        """
        sources: list[ClientSourceFactory] = [lambda uow: RegisteredClientSource(uow.oauth_clients)]
        if self._settings.client_metadata_documents_enabled:
            sources.append(
                lambda uow: MetadataDocumentClientSource(
                    uow.oauth_clients,
                    client_metadata,
                    allowed_redirect_uris=registration_policy.allowed_redirect_uris,
                )
            )
        return tuple(sources)

    def _registration_policy(self) -> RegistrationPolicy:
        """The redirect URIs and registration limits the operator configured."""
        return RegistrationPolicy(
            allowed_redirect_uris=RedirectUriAllowList.of(self._settings.dcr_allowed_redirect_uris),
            per_ip_limit=self._settings.dcr_rate_limit,
            per_ip_window=self._settings.dcr_rate_window,
            max_unused_clients=self._settings.dcr_max_unused_clients,
        )

    def _client_document_url(self) -> str | None:
        """The gateway's client metadata document, when an authorization server can fetch it.

        A client id must be an https URL, so a gateway served over plain http
        falls back to dynamic registration.
        """
        if not self._settings.public_base.startswith("https://"):
            return None
        return f"{self._settings.public_base}{UPSTREAM_CLIENT_DOCUMENT_PATH}"

    def _build_cipher(self) -> SecretCipher | None:
        # without keys no upstream token is stored, so upstream_oauth servers error
        # clearly rather than storing plaintext; static headers stay plaintext.
        if not self._settings.token_encryption_keys:
            return None
        return token_cipher(self._settings)

    async def _warn_of_plaintext_static_headers(
        self, units: SqlAlchemyUnitOfWorkFactory, *, keyless: bool
    ) -> None:
        """Say how many servers keep header values in plaintext; never which, nor the values."""
        async with units.open() as uow:
            servers = await uow.servers.count_plaintext_headers()
        if servers:
            log.warning(
                "static_headers.plaintext",
                servers=servers,
                reason="no_encryption_key" if keyless else "awaiting_reencryption_pass",
            )

    async def _ensure_initial_service_key(
        self,
        units: SqlAlchemyUnitOfWorkFactory,
        hasher: Sha256SecretHasher,
        generator: OsSecretGenerator | SecretGenerator,
    ) -> None:
        if not self._settings.initial_service_key:
            return
        async with units.open() as uow:
            await ApiKeyService(uow, hasher=hasher, generator=generator).ensure_initial_service_key(
                self._settings.initial_service_key
            )

    def _start_oidc_provider(self) -> OidcProvider | None:
        """The configured identity provider, discovering its issuer in the background.

        Startup does not wait for the issuer: an installer that creates the realm
        only once the gateway is ready would otherwise never see it ready.
        """
        # discovery is retried in the background, never awaited here
        if self._overrides.oidc_provider is not None:
            return self._overrides.oidc_provider
        provider = build_provider(self._settings)
        if provider is not None:
            self._run(provider)
        return provider

    @staticmethod
    def _server_change(
        upstream_sessions: UpstreamSessionPool,
    ) -> Callable[[InvalidationEvent], Awaitable[None]]:
        async def on_event(event: InvalidationEvent) -> None:
            if event.entity_type == "server":
                await upstream_sessions.invalidate(event.key)

        return on_event

    @staticmethod
    def _config_refresh(
        runtime_config: RuntimeConfig,
    ) -> Callable[[InvalidationEvent], Awaitable[None]]:
        async def on_event(event: InvalidationEvent) -> None:
            if event.entity_type == "config":
                await runtime_config.refresh()

        return on_event
