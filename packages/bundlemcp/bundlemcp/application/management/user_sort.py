from enum import StrEnum


class UserSort(StrEnum):
    """The order a listing of users comes in, by when each user was first provisioned."""

    OLDEST_FIRST = "created"
    NEWEST_FIRST = "-created"
