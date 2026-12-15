"""The cross-server list of tools with an unacknowledged change."""

from bundlemcp.api.http.pagination import PageProvider
from bundlemcp.api.http.route import route
from bundlemcp.api.http.service_providers import ToolHistoryServiceProvider
from bundlemcp.api.management.controllers.management_controller import ManagementController
from bundlemcp.application.schemas import Page, ToolRead
from bundlemcp.domain.access.api_key_scope import ApiKeyScope


class ChangedToolController(ManagementController):
    prefix = "/changed-tools"
    tags = ("upstreams",)

    @route.get("", access=ApiKeyScope.READ)
    async def list_changed_tools(
        self, service: ToolHistoryServiceProvider, page: PageProvider
    ) -> Page[ToolRead]:
        """Every tool with a change no admin has acknowledged, oldest change first."""
        return await service.changed(offset=page.offset, limit=page.limit)
