"""Searching, filtering and sorting users through the management API (MGMT-24)."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from bundlemcp.domain.access.user import User
from bundlemcp.infrastructure.postgres.engine import session_factory
from bundlemcp.infrastructure.postgres.sqlalchemy_unit_of_work import SqlAlchemyUnitOfWorkFactory

NOW = datetime(2026, 12, 1, 12, tzinfo=UTC)
USERS_IDP = "https://auth.example.org/realms/users"
STAFF_IDP = "https://admin.example.org/realms/staff"


@pytest.fixture
async def seeded(engine, redis):
    """Three users of one identity provider and one of another, a day apart."""
    users = [
        User(oidc_issuer=USERS_IDP, oidc_sub="a", email="Ana@Example.org", created_at=NOW),
        User(
            oidc_issuer=USERS_IDP,
            oidc_sub="b",
            email="ben@example.org",
            is_active=False,
            created_at=NOW + timedelta(days=1),
        ),
        User(
            oidc_issuer=USERS_IDP,
            oidc_sub="c",
            email="carla@other.net",
            created_at=NOW + timedelta(days=2),
        ),
        User(
            oidc_issuer=STAFF_IDP,
            oidc_sub="5f0c-staff",
            display_name="Dora",
            is_admin=True,
            created_at=NOW + timedelta(days=3),
        ),
    ]
    units = SqlAlchemyUnitOfWorkFactory(session_factory(engine), redis)
    async with units.open() as uow:
        for user in users:
            uow.users.add(user)
        await uow.commit()
    return users


def _emails(body: dict) -> list[str | None]:
    return [u["email"] for u in body["items"]]


async def test_mgmt24_search_by_part_of_an_email(service_client, seeded):
    """MGMT-24: q matches part of an email ignoring case, and total counts the matches."""
    resp = await service_client.get("/api/v1/users", params={"q": "EXAMPLE"})
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert _emails(body) == ["Ana@Example.org", "ben@example.org"]
    assert body["total"] == 2


async def test_mgmt24_search_by_whole_subject(service_client, seeded):
    """MGMT-24: q equal to a whole subject finds that user; part of it finds nobody."""
    whole = (await service_client.get("/api/v1/users", params={"q": "5f0c-staff"})).json()
    assert [u["display_name"] for u in whole["items"]] == ["Dora"]
    part = (await service_client.get("/api/v1/users", params={"q": "5f0c"})).json()
    assert part["total"] == 0


async def test_mgmt24_filters_combine(service_client, seeded):
    """MGMT-24: issuer and status narrow together."""
    resp = await service_client.get(
        "/api/v1/users", params={"issuer": USERS_IDP, "is_active": "false"}
    )
    assert _emails(resp.json()) == ["ben@example.org"]


async def test_mgmt24_newest_first(service_client, seeded):
    """MGMT-24: sort=-created returns the most recently provisioned user first."""
    resp = await service_client.get("/api/v1/users", params={"sort": "-created", "limit": 1})
    body = resp.json()
    assert [u["display_name"] for u in body["items"]] == ["Dora"]
    assert body["total"] == 4


async def test_mgmt24_default_listing_unchanged(service_client, seeded):
    """MGMT-24: without parameters the listing is every user, oldest first, as before."""
    body = (await service_client.get("/api/v1/users")).json()
    assert body["offset"] == 0 and body["limit"] == 50
    assert body["total"] == 4
    assert body["items"][0]["email"] == "Ana@Example.org"


async def test_mgmt24_user_carries_issuer_subject_and_signup(service_client, seeded):
    """MGMT-24: each listed user shows its issuer, subject and provisioning time."""
    first = (await service_client.get("/api/v1/users", params={"limit": 1})).json()["items"][0]
    assert first["issuer"] == USERS_IDP
    assert first["subject"] == "a"
    assert datetime.fromisoformat(first["created_at"]) == NOW


async def test_mgmt24_issuers_with_counts(service_client, seeded):
    """MGMT-24: users:issuers lists every issuer with its number of users."""
    resp = await service_client.get("/api/v1/users:issuers")
    assert resp.status_code == 200, resp.text
    assert resp.json() == [
        {"issuer": STAFF_IDP, "users": 1},
        {"issuer": USERS_IDP, "users": 3},
    ]


@pytest.mark.parametrize(
    "params",
    [{"sort": "email"}, {"created_from": "yesterday"}, {"is_active": "maybe"}],
)
async def test_mgmt24_malformed_parameters_are_rejected(service_client, params):
    """MGMT-24: an unknown sort, a malformed time or a malformed boolean is a 422."""
    assert (await service_client.get("/api/v1/users", params=params)).status_code == 422


async def test_mgmt24_blank_search_is_ignored(service_client, seeded):
    """MGMT-24: a q that is blank after trimming lists every user."""
    body = (await service_client.get("/api/v1/users", params={"q": "  "})).json()
    assert body["total"] == 4


async def test_mgmt24_search_by_id(service_client, seeded):
    """MGMT-24: q equal to a user's id finds that user."""
    carla = next(u for u in seeded if u.email == "carla@other.net")
    body = (await service_client.get("/api/v1/users", params={"q": str(carla.id)})).json()
    assert [uuid.UUID(u["id"]) for u in body["items"]] == [carla.id]
