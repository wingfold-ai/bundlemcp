"""The in-memory and the SQL user repositories search, filter and order alike (MGMT-24)."""

import uuid
from collections.abc import AsyncIterator, Callable
from contextlib import AbstractAsyncContextManager
from datetime import UTC, datetime, timedelta

import pytest
from bundlemcp.application.contracts.persistence.issuer_user_count import IssuerUserCount
from bundlemcp.application.management.user_filter import UserFilter
from bundlemcp.application.management.user_sort import UserSort
from bundlemcp.domain.access.user import User
from bundlemcp.domain.bundles.bundle import Bundle
from bundlemcp.domain.endpoints.endpoint import Endpoint
from bundlemcp.domain.oauth.oauth_client import OAuthClient
from bundlemcp.domain.oauth.oauth_consent import OAuthConsent
from bundlemcp.infrastructure.memory.in_memory_unit_of_work import InMemoryUnitOfWorkFactory
from bundlemcp.infrastructure.postgres.engine import session_factory
from bundlemcp.infrastructure.postgres.sqlalchemy_unit_of_work import SqlAlchemyUnitOfWorkFactory

NOW = datetime(2026, 12, 1, 12, tzinfo=UTC)
USERS_IDP = "https://auth.example.org/realms/users"
STAFF_IDP = "https://admin.example.org/realms/staff"

ANA = uuid.UUID("10000000-0000-4000-8000-000000000000")
BEN = uuid.UUID("20000000-0000-4000-8000-000000000000")
CARLA = uuid.UUID("30000000-0000-4000-8000-000000000000")
DORA = uuid.UUID("40000000-0000-4000-8000-000000000000")
EVE = uuid.UUID("50000000-0000-4000-8000-000000000000")
TIE = uuid.UUID("f0000000-0000-4000-8000-000000000000")


def _users() -> list[User]:
    """Users that each filter field tells apart; two share a creation time."""
    return [
        User(
            id=ANA,
            oidc_issuer=USERS_IDP,
            oidc_sub="sub-ana",
            email="Ana@Example.org",
            display_name="Ana Alpha",
            created_at=NOW - timedelta(days=4),
        ),
        User(
            id=BEN,
            oidc_issuer=USERS_IDP,
            oidc_sub="sub-ben",
            email="ben@example.org",
            display_name="Ben 50%_off",
            is_active=False,
            created_at=NOW - timedelta(days=3),
        ),
        User(
            id=CARLA,
            oidc_issuer=USERS_IDP,
            oidc_sub="sub-carla",
            email="carla@other.net",
            created_at=NOW - timedelta(days=2),
        ),
        User(
            id=DORA,
            oidc_issuer=STAFF_IDP,
            oidc_sub="5f0c9a7e-staff-dora",
            email=None,
            display_name="Dora",
            is_admin=True,
            created_at=NOW - timedelta(days=1),
        ),
        User(
            id=EVE,
            oidc_issuer=USERS_IDP,
            oidc_sub="sub-eve",
            email="eve@example.org",
            created_at=NOW,
        ),
        User(
            id=TIE,
            oidc_issuer=USERS_IDP,
            oidc_sub="sub-tie",
            email="tie@example.org",
            created_at=NOW,
        ),
    ]


ACTIVE_CONSENT = {ANA}
"""Users holding an active consent; Ben's only consent is revoked."""

FILTERS: dict[str, UserFilter] = {
    "q_email_any_case": UserFilter(q="EXAMPLE.ORG"),
    "q_display_name": UserFilter(q="alpha"),
    "q_literal_percent_and_underscore": UserFilter(q="50%_"),
    "q_subject_exact": UserFilter(q="5f0c9a7e-staff-dora"),
    "q_subject_part_misses": UserFilter(q="5f0c9a7e-staff"),
    "q_id_exact": UserFilter(q=str(CARLA)),
    "q_blank_ignored": UserFilter(q="   "),
    "issuer": UserFilter(issuer=STAFF_IDP),
    "is_admin": UserFilter(is_admin=True),
    "is_active_false": UserFilter(is_active=False),
    "has_consents": UserFilter(has_consents=True),
    "has_no_consents": UserFilter(has_consents=False),
    "created_range": UserFilter(
        created_from=NOW - timedelta(days=3), created_to=NOW - timedelta(days=1)
    ),
    "combined": UserFilter(q="example", issuer=USERS_IDP, is_active=True),
    "newest_first": UserFilter(sort=UserSort.NEWEST_FIRST),
}

Opener = Callable[[], AbstractAsyncContextManager]


@pytest.fixture(params=["memory", "sqlite"])
async def opener(request, engine, redis) -> AsyncIterator[Opener]:
    """A unit-of-work opener of either kind, seeded with the same users and consents."""
    if request.param == "memory":
        units = InMemoryUnitOfWorkFactory()
    else:
        units = SqlAlchemyUnitOfWorkFactory(session_factory(engine), redis)
    async with units.open() as uow:
        bundle = Bundle(name="b")
        uow.bundles.add(bundle)
        await uow.commit()
        endpoint = Endpoint(name="e", bundle_id=bundle.id)
        uow.endpoints.add(endpoint)
        uow.oauth_clients.add(OAuthClient(client_id="c"))
        for user in _users():
            uow.users.add(user)
        await uow.commit()
        uow.consents.add(OAuthConsent(user_id=ANA, client_id="c", endpoint_id=endpoint.id))
        uow.consents.add(
            OAuthConsent(user_id=BEN, client_id="c", endpoint_id=endpoint.id, revoked_at=NOW)
        )
        await uow.commit()
    yield units.open


async def _listed(opener: Opener, filter_: UserFilter, *, offset=0, limit=100):
    async with opener() as uow:
        return await uow.users.page(filter_, offset=offset, limit=limit)


def _expected(filter_: UserFilter) -> list[uuid.UUID]:
    matching = [
        u for u in _users() if filter_.matches(u, has_active_consent=u.id in ACTIVE_CONSENT)
    ]
    ordered = sorted(
        matching,
        key=lambda u: (u.created_at, str(u.id)),
        reverse=filter_.sort == UserSort.NEWEST_FIRST,
    )
    return [u.id for u in ordered]


@pytest.mark.parametrize("case", list(FILTERS))
async def test_mgmt24_filters_agree_across_repositories(opener, case):
    """MGMT-24: each search and filter selects the same users in the same order from both
    repositories, and the total counts them."""
    filter_ = FILTERS[case]
    expected = _expected(filter_)
    page = await _listed(opener, filter_)
    assert [u.id for u in page.items] == expected
    assert page.total == len(expected)


async def test_mgmt24_search_semantics(opener):
    """MGMT-24: the search matches email and display name ignoring case and treats % and _
    literally; subject and id match only whole."""
    by_email = await _listed(opener, UserFilter(q="EXAMPLE.ORG"))
    assert {u.id for u in by_email.items} == {ANA, BEN, EVE, TIE}
    literal = await _listed(opener, UserFilter(q="50%_"))
    assert [u.id for u in literal.items] == [BEN]
    assert (await _listed(opener, UserFilter(q="%"))).total == 1
    assert [u.id for u in (await _listed(opener, UserFilter(q="5f0c9a7e-staff-dora"))).items] == [
        DORA
    ]
    assert (await _listed(opener, UserFilter(q="5f0c9a7e-staff"))).total == 0
    assert [u.id for u in (await _listed(opener, UserFilter(q=str(CARLA)))).items] == [CARLA]


async def test_mgmt24_consents_count_only_while_active(opener):
    """MGMT-24: a user whose only consent was revoked counts as holding none."""
    holding = await _listed(opener, UserFilter(has_consents=True))
    assert [u.id for u in holding.items] == [ANA]
    without = await _listed(opener, UserFilter(has_consents=False))
    assert BEN in {u.id for u in without.items}


async def test_mgmt24_both_orders_break_ties_by_id(opener):
    """MGMT-24: oldest first is the default; newest first reverses it, ties included."""
    oldest = [u.id for u in (await _listed(opener, UserFilter())).items]
    assert oldest == [ANA, BEN, CARLA, DORA, EVE, TIE]
    newest = [u.id for u in (await _listed(opener, UserFilter(sort="-created"))).items]
    assert newest == list(reversed(oldest))


async def test_mgmt24_paging_cuts_the_filtered_list(opener):
    """MGMT-24: paging applies to the matching users and the total counts all of them."""
    page = await _listed(opener, UserFilter(issuer=USERS_IDP), offset=2, limit=2)
    assert [u.id for u in page.items] == [CARLA, EVE]
    assert page.total == 5


async def test_mgmt24_issuer_counts(opener):
    """MGMT-24: every issuer with users is listed with its count, ordered by issuer."""
    async with opener() as uow:
        counts = await uow.users.issuer_counts()
    assert counts == [
        IssuerUserCount(issuer=STAFF_IDP, users=1),
        IssuerUserCount(issuer=USERS_IDP, users=5),
    ]
