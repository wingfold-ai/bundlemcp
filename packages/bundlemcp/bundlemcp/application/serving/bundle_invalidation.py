"""Telling the clients of bundles that what they are served has changed."""

import uuid

from bundlemcp.application.contracts.persistence.invalidation_event import (
    EntityType,
    InvalidationEvent,
)
from bundlemcp.application.contracts.persistence.unit_of_work import UnitOfWork

# every list a whole server's absence or return changes
EVERY_LIST: tuple[EntityType, ...] = ("bundle", "bundle_prompt", "bundle_resource")
TOOLS_LIST: tuple[EntityType, ...] = ("bundle",)
BUNDLE_PAGE_SIZE = 200


async def invalidate_server_bundles(
    uow: UnitOfWork, server_id: uuid.UUID, lists: tuple[EntityType, ...] = TOOLS_LIST
) -> None:
    """Invalidate every bundle the server belongs to, once the commit lands."""
    for membership in await uow.memberships.for_server(server_id):
        bundle = await uow.bundles.get(membership.bundle_id)
        if bundle is not None:
            for entity_type in lists:
                uow.invalidate(
                    InvalidationEvent(entity_type=entity_type, key=bundle.name, action="updated")
                )


async def invalidate_every_bundle(
    uow: UnitOfWork, lists: tuple[EntityType, ...] = TOOLS_LIST
) -> None:
    """Invalidate every bundle, once the commit lands: a gateway-wide serving change."""
    offset = 0
    while True:
        page = await uow.bundles.page(offset=offset, limit=BUNDLE_PAGE_SIZE)
        for bundle in page.items:
            for entity_type in lists:
                uow.invalidate(
                    InvalidationEvent(entity_type=entity_type, key=bundle.name, action="updated")
                )
        offset += len(page.items)
        if not page.items or offset >= page.total:
            return
