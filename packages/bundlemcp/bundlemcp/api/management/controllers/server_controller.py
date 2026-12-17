"""Upstream server registry routes, including upstream OAuth client configuration."""

from typing import Annotated

from fastapi import HTTPException, Query, status

from bundlemcp.api.http.management_auth import PrincipalProvider
from bundlemcp.api.http.pagination import PageProvider
from bundlemcp.api.http.route import route
from bundlemcp.api.http.service_providers import (
    ServerInspectionServiceProvider,
    ServerJsonImporterProvider,
    ServerServiceProvider,
    ToolAvailabilityServiceProvider,
    ToolHistoryServiceProvider,
    UpstreamOAuthConfigServiceProvider,
)
from bundlemcp.api.management.controllers.management_controller import ManagementController
from bundlemcp.application.schemas import (
    DiscoveryResult,
    Page,
    ServerInspection,
    ServerInspectRequest,
    ServerJsonDraft,
    ServerJsonImport,
    ServerRead,
    ServerUpsert,
    ToolAcknowledgeAll,
    ToolRead,
    ToolVersionRead,
    UpstreamOAuthClientRead,
    UpstreamOAuthConfig,
    UpstreamOAuthStatusRead,
)
from bundlemcp.domain.access.api_key_scope import ApiKeyScope


class ServerController(ManagementController):
    prefix = "/upstreams"
    tags = ("upstreams",)

    @route.get("", access=ApiKeyScope.READ)
    async def list_servers(
        self, service: ServerServiceProvider, page: PageProvider
    ) -> Page[ServerRead]:
        return await service.list(offset=page.offset, limit=page.limit)

    @route.post(":inspect", access=ApiKeyScope.UPSTREAMS_WRITE)
    async def inspect_server(
        self, body: ServerInspectRequest, service: ServerInspectionServiceProvider
    ) -> ServerInspection:
        """Probe a URL without registering it: what it is and what registering it takes."""
        return await service.inspect(body)

    @route.post(":from-server-json", access=ApiKeyScope.UPSTREAMS_WRITE)
    async def draft_from_server_json(
        self, body: ServerJsonImport, importer: ServerJsonImporterProvider
    ) -> ServerJsonDraft:
        """Draft a registration from an MCP Registry server.json; nothing is stored."""
        return importer.draft(body.document)

    @route.get("/{name}", access=ApiKeyScope.READ)
    async def get_server(self, name: str, service: ServerServiceProvider) -> ServerRead:
        return await service.get(name)

    @route.put("/{name}", access=ApiKeyScope.UPSTREAMS_WRITE)
    async def upsert_server(
        self,
        name: str,
        body: ServerUpsert,
        service: ServerServiceProvider,
        principal: PrincipalProvider,
    ) -> ServerRead:
        if body.name != name:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT, "body.name must match path name"
            )
        return await service.upsert(body, actor=principal)

    @route.delete(
        "/{name}", status_code=status.HTTP_204_NO_CONTENT, access=ApiKeyScope.UPSTREAMS_WRITE
    )
    async def delete_server(self, name: str, service: ServerServiceProvider) -> None:
        await service.delete(name)

    @route.post("/{name}:rename", access=ApiKeyScope.UPSTREAMS_WRITE)
    async def rename_server(
        self, name: str, new_name: str, service: ServerServiceProvider, force: bool = False
    ) -> ServerRead:
        return await service.rename(name, new_name, force=force)

    @route.get("/{name}/tools", access=ApiKeyScope.READ)
    async def list_tools(
        self, name: str, service: ServerServiceProvider, page: PageProvider
    ) -> Page[ToolRead]:
        return await service.list_tools(name, offset=page.offset, limit=page.limit)

    @route.get("/{name}/tools/{tool}/versions", access=ApiKeyScope.READ)
    async def list_tool_versions(
        self, name: str, tool: str, service: ToolHistoryServiceProvider
    ) -> list[ToolVersionRead]:
        """Every kept definition of the tool, newest first: up to the newest 50."""
        return await service.versions(name, tool)

    @route.post("/{name}/tools:acknowledge", access=ApiKeyScope.UPSTREAMS_WRITE)
    async def acknowledge_tools(
        self,
        name: str,
        body: ToolAcknowledgeAll,
        service: ToolHistoryServiceProvider,
        principal: PrincipalProvider,
    ) -> list[ToolRead]:
        """Approve several changed tools of this server at the versions the caller reviewed,
        all or none: 404 names a tool the server does not have, 409 one that changed again.
        Returns the tools approved. There is deliberately no approval across servers."""
        return await service.acknowledge_all(name, body.tools, principal=principal)

    @route.post("/{name}/tools/{tool}:acknowledge", access=ApiKeyScope.UPSTREAMS_WRITE)
    async def acknowledge_tool(
        self,
        name: str,
        tool: str,
        service: ToolHistoryServiceProvider,
        principal: PrincipalProvider,
    ) -> ToolRead:
        """Approve the tool's current definition: clears its changed marker, and a tool that
        was awaiting approval is served from then on."""
        return await service.acknowledge(name, tool, principal=principal)

    @route.post("/{name}/tools/{tool}:deactivate", access=ApiKeyScope.UPSTREAMS_WRITE)
    async def deactivate_tool(
        self,
        name: str,
        tool: str,
        service: ToolAvailabilityServiceProvider,
        principal: PrincipalProvider,
    ) -> ToolRead:
        """Stop serving the tool in every bundle, keeping its curation, until it is activated."""
        return await service.deactivate(name, tool, principal=principal)

    @route.post("/{name}/tools/{tool}:activate", access=ApiKeyScope.UPSTREAMS_WRITE)
    async def activate_tool(
        self,
        name: str,
        tool: str,
        service: ToolAvailabilityServiceProvider,
        principal: PrincipalProvider,
    ) -> ToolRead:
        """Serve a deactivated tool again, with its curation in every bundle."""
        return await service.activate(name, tool, principal=principal)

    @route.post("/{name}:refresh-tools", access=ApiKeyScope.UPSTREAMS_WRITE)
    async def refresh_tools(
        self,
        name: str,
        service: ServerServiceProvider,
        prune: Annotated[
            bool,
            Query(
                description="Also delete the tools the upstream no longer lists, with their "
                "curation in every bundle; only done when the probe succeeds"
            ),
        ] = False,
    ) -> DiscoveryResult:
        return await service.refresh_tools(name, prune=prune)

    # --- upstream OAuth client config + status ---

    @route.put("/{name}/upstream-oauth", access=ApiKeyScope.UPSTREAMS_WRITE)
    async def set_upstream_oauth(
        self, name: str, body: UpstreamOAuthConfig, service: UpstreamOAuthConfigServiceProvider
    ) -> UpstreamOAuthClientRead:
        return await service.set_client(name, body)

    @route.get("/{name}/upstream-oauth", access=ApiKeyScope.READ)
    async def upstream_oauth_status(
        self, name: str, service: UpstreamOAuthConfigServiceProvider
    ) -> UpstreamOAuthStatusRead:
        return await service.status(name)

    @route.post("/{name}/upstream-oauth:connect", access=ApiKeyScope.UPSTREAMS_WRITE)
    async def connect_upstream_oauth_client(
        self, name: str, service: UpstreamOAuthConfigServiceProvider
    ) -> UpstreamOAuthStatusRead:
        """Obtain the shared connection of a client-credentials client now."""
        return await service.connect_client(name)

    @route.delete(
        "/{name}/upstream-oauth/token",
        status_code=status.HTTP_204_NO_CONTENT,
        access=ApiKeyScope.UPSTREAMS_WRITE,
    )
    async def disconnect_upstream_oauth(
        self, name: str, service: UpstreamOAuthConfigServiceProvider
    ) -> None:
        await service.disconnect(name)
