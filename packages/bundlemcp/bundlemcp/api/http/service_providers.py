"""Providers that build a request-scoped service from the shared collaborators.

One per service. A route asks for ``ServerServiceProvider`` and receives a
``ServerService`` bound to this request's unit of work.
"""

from typing import Annotated

from fastapi import Depends, Request

from bundlemcp.api.http.providers import UnitOfWorkProvider
from bundlemcp.application.auth.admin_session_service import AdminSessionService
from bundlemcp.application.auth.auth_service import AuthService
from bundlemcp.application.auth.caller_resolver import CallerResolver
from bundlemcp.application.inspection.inspector_service import InspectorService
from bundlemcp.application.management.api_key_service import ApiKeyService
from bundlemcp.application.management.audit_export_service import AuditExportService
from bundlemcp.application.management.audit_service import AuditService
from bundlemcp.application.management.bundle_prompt_service import BundlePromptService
from bundlemcp.application.management.bundle_resource_service import BundleResourceService
from bundlemcp.application.management.bundle_service import BundleService
from bundlemcp.application.management.config_export_service import ConfigExportService
from bundlemcp.application.management.config_import_service import ConfigImportService
from bundlemcp.application.management.config_service import ConfigService
from bundlemcp.application.management.endpoint_service import EndpointService
from bundlemcp.application.management.live_log_service import LiveLogService
from bundlemcp.application.management.member_curation_service import MemberCurationService
from bundlemcp.application.management.profile_service import ProfileService
from bundlemcp.application.management.server_inspection_service import ServerInspectionService
from bundlemcp.application.management.server_json_importer import ServerJsonImporter
from bundlemcp.application.management.server_service import ServerService
from bundlemcp.application.management.tool_availability_service import ToolAvailabilityService
from bundlemcp.application.management.tool_history_service import ToolHistoryService
from bundlemcp.application.management.upstream_oauth_config_service import (
    UpstreamOAuthConfigService,
)
from bundlemcp.application.management.user_service import UserService
from bundlemcp.domain.servers.tool_serving_settings import ToolServingSettings


async def get_tool_serving(request: Request) -> ToolServingSettings:
    """The settings that decide which tools are served, as this replica has them cached."""
    return (await request.app.state.container.runtime_config.settings()).tool_serving


ToolServingProvider = Annotated[ToolServingSettings, Depends(get_tool_serving)]


def get_server_service(
    request: Request, uow: UnitOfWorkProvider, serving: ToolServingProvider
) -> ServerService:
    container = request.app.state.container
    return ServerService(
        uow,
        discovery=container.discovery,
        public_base=container.settings.public_base,
        serving=serving,
    )


def get_tool_history_service(
    uow: UnitOfWorkProvider, serving: ToolServingProvider
) -> ToolHistoryService:
    return ToolHistoryService(uow, serving=serving)


def get_tool_availability_service(
    uow: UnitOfWorkProvider, serving: ToolServingProvider
) -> ToolAvailabilityService:
    return ToolAvailabilityService(uow, serving=serving)


def get_server_inspection_service(
    request: Request, uow: UnitOfWorkProvider
) -> ServerInspectionService:
    container = request.app.state.container
    return ServerInspectionService(
        uow,
        container.upstream_probe,
        container.connection_diagnoser,
        public_base=container.settings.public_base,
    )


def get_server_json_importer() -> ServerJsonImporter:
    return ServerJsonImporter()


def get_upstream_oauth_config_service(
    request: Request, uow: UnitOfWorkProvider
) -> UpstreamOAuthConfigService:
    container = request.app.state.container
    return UpstreamOAuthConfigService(
        uow, cipher=container.token_cipher, connections=container.upstream_connections
    )


def get_bundle_service(
    request: Request, uow: UnitOfWorkProvider, serving: ToolServingProvider
) -> BundleService:
    return BundleService(
        uow, public_base=request.app.state.container.settings.public_base, serving=serving
    )


def get_bundle_prompt_service(uow: UnitOfWorkProvider) -> BundlePromptService:
    return BundlePromptService(uow)


def get_bundle_resource_service(uow: UnitOfWorkProvider) -> BundleResourceService:
    return BundleResourceService(uow)


def get_member_curation_service(uow: UnitOfWorkProvider) -> MemberCurationService:
    return MemberCurationService(uow)


def get_live_log_service(request: Request) -> LiveLogService:
    return LiveLogService(request.app.state.container.live_log_buffer)


def get_inspector_service(request: Request) -> InspectorService:
    container = request.app.state.container
    return InspectorService(
        container.unit_of_work_factory,
        container.inspector_connector,
        container.endpoint_clients,
        container.upstream_credentials,
    )


def get_endpoint_service(request: Request, uow: UnitOfWorkProvider) -> EndpointService:
    return EndpointService(uow, profiles=request.app.state.container.profiles)


def get_profile_service(request: Request) -> ProfileService:
    return ProfileService(request.app.state.container.profiles)


def get_api_key_service(request: Request, uow: UnitOfWorkProvider) -> ApiKeyService:
    container = request.app.state.container
    return ApiKeyService(uow, hasher=container.secret_hasher, generator=container.secret_generator)


def get_user_service(request: Request, uow: UnitOfWorkProvider) -> UserService:
    return UserService(uow, clock=request.app.state.container.clock)


def get_config_service(uow: UnitOfWorkProvider) -> ConfigService:
    return ConfigService(uow)


def get_config_export_service(request: Request, uow: UnitOfWorkProvider) -> ConfigExportService:
    return ConfigExportService(uow, cipher=request.app.state.container.token_cipher)


def get_config_import_service(
    request: Request, serving: ToolServingProvider
) -> ConfigImportService:
    # the import owns its transaction, so it opens its own unit of work
    container = request.app.state.container
    return ConfigImportService(
        container.unit_of_work_factory,
        container.discovery,
        cipher=container.token_cipher,
        connections=container.upstream_connections,
        profiles=container.profiles,
        public_base=container.settings.public_base,
        serving=serving,
    )


def get_audit_service(uow: UnitOfWorkProvider) -> AuditService:
    return AuditService(uow)


def get_audit_export_service(request: Request) -> AuditExportService:
    return AuditExportService(request.app.state.container.unit_of_work_factory)


def get_auth_service(request: Request, uow: UnitOfWorkProvider) -> AuthService:
    container = request.app.state.container
    return AuthService(uow, clock=container.clock, hasher=container.secret_hasher)


def get_admin_session_service(request: Request, uow: UnitOfWorkProvider) -> AdminSessionService:
    return AdminSessionService(uow, request.app.state.container.admin_sessions)


def get_caller_resolver(request: Request, uow: UnitOfWorkProvider) -> CallerResolver:
    container = request.app.state.container
    return CallerResolver(
        uow, container.admin_sessions, clock=container.clock, hasher=container.secret_hasher
    )


ServerServiceProvider = Annotated[ServerService, Depends(get_server_service)]
ToolHistoryServiceProvider = Annotated[ToolHistoryService, Depends(get_tool_history_service)]
ToolAvailabilityServiceProvider = Annotated[
    ToolAvailabilityService, Depends(get_tool_availability_service)
]
ServerInspectionServiceProvider = Annotated[
    ServerInspectionService, Depends(get_server_inspection_service)
]
ServerJsonImporterProvider = Annotated[ServerJsonImporter, Depends(get_server_json_importer)]
UpstreamOAuthConfigServiceProvider = Annotated[
    UpstreamOAuthConfigService, Depends(get_upstream_oauth_config_service)
]
BundleServiceProvider = Annotated[BundleService, Depends(get_bundle_service)]
BundlePromptServiceProvider = Annotated[BundlePromptService, Depends(get_bundle_prompt_service)]
BundleResourceServiceProvider = Annotated[
    BundleResourceService, Depends(get_bundle_resource_service)
]
MemberCurationServiceProvider = Annotated[
    MemberCurationService, Depends(get_member_curation_service)
]


LiveLogServiceProvider = Annotated[LiveLogService, Depends(get_live_log_service)]
InspectorServiceProvider = Annotated[InspectorService, Depends(get_inspector_service)]
EndpointServiceProvider = Annotated[EndpointService, Depends(get_endpoint_service)]
ProfileServiceProvider = Annotated[ProfileService, Depends(get_profile_service)]
ApiKeyServiceProvider = Annotated[ApiKeyService, Depends(get_api_key_service)]
UserServiceProvider = Annotated[UserService, Depends(get_user_service)]
ConfigServiceProvider = Annotated[ConfigService, Depends(get_config_service)]
ConfigExportServiceProvider = Annotated[ConfigExportService, Depends(get_config_export_service)]
ConfigImportServiceProvider = Annotated[ConfigImportService, Depends(get_config_import_service)]
AuditServiceProvider = Annotated[AuditService, Depends(get_audit_service)]
AuditExportServiceProvider = Annotated[AuditExportService, Depends(get_audit_export_service)]
AuthServiceProvider = Annotated[AuthService, Depends(get_auth_service)]
AdminSessionServiceProvider = Annotated[AdminSessionService, Depends(get_admin_session_service)]
CallerResolverProvider = Annotated[CallerResolver, Depends(get_caller_resolver)]
