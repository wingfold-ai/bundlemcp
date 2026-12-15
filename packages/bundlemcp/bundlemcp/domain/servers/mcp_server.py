import hashlib
import json
import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from bundlemcp.domain.servers.connection_state import ConnectionState
from bundlemcp.domain.servers.discovery_inputs import DiscoveryInputs
from bundlemcp.domain.servers.forward_header_rules import CALLER_TOKEN_HEADER
from bundlemcp.domain.servers.health_status import HealthStatus
from bundlemcp.domain.servers.identity_mode import IdentityMode
from bundlemcp.domain.servers.internal_host import is_internal_host
from bundlemcp.domain.servers.listing_snapshot_mode import ListingSnapshotMode
from bundlemcp.domain.servers.protocol_mode import NegotiationMode, ProtocolMode
from bundlemcp.domain.servers.server_auth_mode import ServerAuthMode
from bundlemcp.domain.servers.server_capabilities import ServerCapabilities
from bundlemcp.domain.servers.server_capability import ServerCapability
from bundlemcp.domain.servers.server_changes import ServerChanges
from bundlemcp.domain.servers.server_observations import ServerObservations
from bundlemcp.domain.servers.tool_approval_policy import ToolApprovalPolicy
from bundlemcp.domain.shared.clock import utcnow


class McpServer(BaseModel):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, description="Identifier of the server")
    name: str = Field(description="Unique server name")
    description: str | None = Field(
        default=None, description="Free-text note about what this server provides"
    )
    url: str = Field(description="Streamable HTTP URL the server is reached at")
    static_headers: dict[str, str] = Field(
        default_factory=dict,
        description="Headers sent on every upstream request, for credentials the server needs",
    )
    forward_headers: dict[str, str] = Field(
        default_factory=dict,
        description="Client headers passed through, mapped from incoming to upstream name",
    )
    auth_mode: ServerAuthMode = Field(
        default=ServerAuthMode.NONE,
        description="How the gateway authenticates to this server",
    )
    identity_mode: IdentityMode = Field(
        default=IdentityMode.SHARED,
        description="Whether callers share one upstream identity or each gets their own",
    )
    send_identity_header: bool = Field(
        default=True,
        description="Whether the calling user's identity is forwarded upstream",
    )
    capabilities: ServerCapabilities = Field(  # source for capability aggregation
        default_factory=ServerCapabilities,
        description="What the server advertised at its last probe. A key is present exactly "
        "when that capability was advertised",
    )
    protocol_mode: ProtocolMode = Field(
        default=NegotiationMode.AUTO,
        description="How the gateway negotiates the MCP revision with this server: 'auto' "
        "probes server/discover and falls back to the initialize handshake, 'session' always "
        "uses the handshake and its session, and a revision date pins that revision",
    )
    listing_snapshot: ListingSnapshotMode = Field(
        default=ListingSnapshotMode.AUTO,
        description="Whether prompt, resource and resource-template lists are served from the "
        "discovery snapshot: 'auto' when the server marked them public, or gave no scope and is "
        "sent nothing that depends on the caller; 'shared' always; 'live' never",
    )
    tool_approval_policy: ToolApprovalPolicy | None = Field(
        default=None,
        description="What clients are served while one of the server's tools has an unapproved "
        "change; None inherits the gateway-wide default",
    )
    protocol_version: str | None = Field(
        default=None,
        description="MCP revision negotiated at the last successful probe, absent until then",
    )
    health_status: HealthStatus = Field(
        default=HealthStatus.UNKNOWN,
        description="Result of the most recent probe: ok, error or unknown",
    )
    last_error: str | None = Field(default=None, description="Why the last probe failed, if it did")
    connection_state: ConnectionState = Field(
        default=ConnectionState.UNKNOWN,
        description="What the last probe found out about the upstream, classified from its "
        "HTTP response",
    )
    last_discovered_at: datetime | None = Field(
        default=None,
        description="When a probe last read the server's tools successfully; None until one has",
    )
    created_at: datetime = Field(
        default_factory=utcnow,
        description="When the record was created",
    )
    updated_at: datetime = Field(
        default_factory=utcnow,
        description="When the record was last changed",
    )

    @classmethod
    def register(cls, name: str, changes: ServerChanges) -> McpServer:
        """A new server configured by its first write.

        Settings the write leaves out take their defaults; whether the caller's identity is
        forwarded defaults to whether the server is on the gateway's own network.
        """
        server = cls(
            name=name,
            url=changes.url,
            send_identity_header=(
                is_internal_host(changes.url)
                if changes.send_identity_header is None
                else changes.send_identity_header
            ),
        )
        server.reconfigure(changes)
        return server

    def reconfigure(self, changes: ServerChanges) -> None:
        """Apply a write of the server's configuration.

        Static header values are write-only, so an empty map keeps the stored headers rather
        than clearing them; the auth mode is then settled by whether headers are stored. A
        setting the write leaves out (``None``) keeps its stored value.
        """
        self.description = changes.description
        self.url = changes.url
        if changes.static_headers:
            self.static_headers = dict(changes.static_headers)
        self.forward_headers = dict(changes.forward_headers)
        self.auth_mode = changes.auth_mode.settled(has_static_headers=bool(self.static_headers))
        self.identity_mode = changes.identity_mode
        if changes.send_identity_header is not None:
            self.send_identity_header = changes.send_identity_header
        if changes.protocol_mode is not None:
            self.protocol_mode = changes.protocol_mode
        if changes.listing_snapshot is not None:
            self.listing_snapshot = changes.listing_snapshot
        if changes.sets_tool_approval_policy:
            self.tool_approval_policy = changes.tool_approval_policy

    @property
    def discovery_inputs(self) -> DiscoveryInputs:
        """The configuration a probe of this server depends on."""
        return DiscoveryInputs(
            url=self.url,
            static_headers=dict(self.static_headers),
            forward_headers=dict(self.forward_headers),
            auth_mode=self.auth_mode,
            identity_mode=self.identity_mode,
            send_identity_header=self.send_identity_header,
            protocol_mode=self.protocol_mode,
        )

    @property
    def observations(self) -> ServerObservations:
        """What probes and live calls found out about this server, without its configuration."""
        return ServerObservations(
            capabilities=self.capabilities,
            protocol_version=self.protocol_version,
            health_status=self.health_status,
            last_error=self.last_error,
            connection_state=self.connection_state,
            last_discovered_at=self.last_discovered_at,
        )

    @property
    def last_probe_succeeded(self) -> bool:
        """The most recent probe reached the upstream and read its tools."""
        return self.connection_state == ConnectionState.READY

    def advertises(self, capability: ServerCapability) -> bool:
        """The upstream advertised this capability at its last successful probe."""
        return self.capabilities.advertises(capability)

    @property
    def accepts_resource_subscriptions(self) -> bool:
        """The upstream said at its last probe that it sends updates of subscribed resources."""
        return self.capabilities.accepts_resource_subscriptions

    @property
    def uses_upstream_oauth(self) -> bool:
        return self.auth_mode == ServerAuthMode.UPSTREAM_OAUTH

    @property
    def is_per_user(self) -> bool:
        return self.identity_mode == IdentityMode.PER_USER

    @property
    def uses_delegated_token(self) -> bool:
        return self.auth_mode == ServerAuthMode.DELEGATED_TOKEN

    @property
    def forwards_caller_token(self) -> bool:
        """The caller's own bearer is passed through to the upstream unchanged."""
        return any(header.lower() == CALLER_TOKEN_HEADER for header in self.forward_headers)

    @property
    def configuration_mismatch(self) -> str | None:
        """Why the last probe's finding contradicts how the server is configured, if it does.

        A server challenged for OAuth but not set up for it, or refused for a
        missing credential while holding none, will keep failing until the
        configuration changes, so this names the change.
        """
        state = self.connection_state
        if state == ConnectionState.OAUTH_REQUIRED and not self.uses_upstream_oauth:
            return "the server asks for OAuth sign-in; switch it to upstream OAuth"
        if (
            state == ConnectionState.CREDENTIAL_REQUIRED
            and not self.static_headers
            and not self.forward_headers
            and self.auth_mode != ServerAuthMode.DELEGATED_TOKEN
        ):
            return "the server refuses requests without a credential; add one as a header"
        return None

    @property
    def is_identity_free(self) -> bool:
        """Nothing the server is sent depends on who the caller is.

        It forwards no client headers, is not sent the caller's identity, and
        authenticates neither per user nor with a token delegated per caller,
        so one upstream session may serve any caller.
        """
        return (
            not self.forward_headers
            and not self.send_identity_header
            and not self.requires_per_user_token
            and not self.uses_delegated_token
        )

    @property
    def config_fingerprint(self) -> str:
        """A digest of everything that shapes a connection to the server.

        Two connections opened under the same fingerprint are interchangeable;
        a change to the URL, a header or the way the server authenticates or
        negotiates yields a different one. Header values enter only the digest.
        """
        material = {
            "url": self.url,
            "static_headers": sorted(self.static_headers.items()),
            "forward_headers": sorted(self.forward_headers.items()),
            "send_identity_header": self.send_identity_header,
            "auth_mode": self.auth_mode.value,
            "identity_mode": self.identity_mode.value,
            "protocol_mode": self.protocol_mode,
        }
        return hashlib.sha256(json.dumps(material, sort_keys=True).encode()).hexdigest()

    @property
    def requires_per_user_token(self) -> bool:
        """Each caller must have connected their own upstream account to use this server."""
        return self.uses_upstream_oauth and self.is_per_user
