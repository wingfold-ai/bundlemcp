"""The user listing's filter model: parsing, defaults and matching (MGMT-24)."""

import uuid

import pytest
from bundlemcp.application.management.user_filter import UserFilter
from bundlemcp.application.management.user_sort import UserSort
from bundlemcp.domain.access.user import User
from pydantic import ValidationError


def test_mgmt24_defaults_list_everyone_oldest_first():
    """MGMT-24: an empty filter narrows nothing and sorts oldest first."""
    filter_ = UserFilter()
    assert filter_.sort == UserSort.OLDEST_FIRST
    assert filter_.matches(User(oidc_issuer="i", oidc_sub="s"), has_active_consent=False)


@pytest.mark.parametrize("blank", ["", "   ", "\t"])
def test_mgmt24_blank_search_is_no_search(blank):
    """MGMT-24: search text that is blank after trimming is ignored."""
    assert UserFilter(q=blank).q is None


def test_mgmt24_search_is_trimmed():
    """MGMT-24: surrounding whitespace is not part of the search."""
    assert UserFilter(q="  ana ").q == "ana"


def test_mgmt24_sort_accepts_only_the_two_orders():
    """MGMT-24: sort is created or -created."""
    assert UserFilter(sort="-created").sort == UserSort.NEWEST_FIRST
    with pytest.raises(ValidationError):
        UserFilter(sort="email")


def test_mgmt24_search_reads_an_id_only_when_it_is_one():
    """MGMT-24: the search text doubles as an id only when it parses as one."""
    some_id = uuid.uuid4()
    assert UserFilter(q=str(some_id)).q_as_id == some_id
    assert UserFilter(q="ana").q_as_id is None


def test_mgmt24_consent_narrowing_uses_the_callers_answer():
    """MGMT-24: has_consents compares against what the caller knows about the user."""
    user = User(oidc_issuer="i", oidc_sub="s")
    assert UserFilter(has_consents=True).matches(user, has_active_consent=True)
    assert not UserFilter(has_consents=True).matches(user, has_active_consent=False)
    assert UserFilter(has_consents=False).matches(user, has_active_consent=False)
