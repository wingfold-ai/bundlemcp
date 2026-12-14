#!/usr/bin/env python3
"""Say whether a newer stable Python minor than .python-version is due, and open its issue.

    uv run python tools/check_python_release.py [--open-issue]

Dependabot does not move the images to a new Python minor: the move changes
.python-version, every image and the CI jobs together, once the compiled
dependencies publish wheels for it. This check makes sure it still happens. It
reads python.org's list of published final releases and takes a minor's release
date from its X.Y.0. Thirty days after a minor newer than the declared one, the
move is due; with --open-issue the check then opens an issue listing its steps,
unless one titled "Move to Python X.Y" is open. From 120 days on it is overdue.

Exit status: 0 when nothing is due or the move is due, 1 when it is overdue, 2
when the release list could not be fetched or read: re-run it, nothing was judged.
"""

import argparse
import datetime
import json
import re
import subprocess
import sys
import urllib.request
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

ROOT = Path(__file__).resolve().parents[1]
RELEASES_URL = (
    "https://www.python.org/api/v2/downloads/release/?is_published=true&pre_release=false"
)
DUE_AFTER_DAYS = 30
OVERDUE_AFTER_DAYS = 120
FIRST_RELEASE = re.compile(r"^Python (\d+)\.(\d+)\.0$")


class Release(BaseModel):
    """One published Python release, as python.org lists it."""

    model_config = ConfigDict(extra="ignore")

    name: str = Field(description="Release name, e.g. 'Python 3.15.0'")
    release_date: datetime.datetime = Field(description="When the release was published")
    pre_release: bool = Field(description="Whether it is an alpha, beta or release candidate")


class Assessment(BaseModel):
    """What the newest stable minor means for the repository today."""

    model_config = ConfigDict(frozen=True)

    declared: str = Field(description="The minor .python-version declares, e.g. '3.15'")
    newest: str = Field(description="The newest stable minor python.org has released")
    released: datetime.date | None = Field(
        description="When the newest minor's X.Y.0 came out; None when it is the declared one"
    )
    outcome: Literal["current", "early", "due", "overdue"] = Field(
        description="'current' when nothing newer exists, 'early' before the move is due, "
        "'due' from 30 days after the release, 'overdue' from 120 days"
    )
    days: int = Field(default=0, description="Days since the newest minor's release")

    @property
    def issue_title(self) -> str:
        return f"Move to Python {self.newest}"

    def summary(self) -> str:
        if self.outcome == "current":
            return f"Python {self.declared} is the newest stable minor; nothing to move."
        if self.outcome == "early":
            due = self.released + datetime.timedelta(days=DUE_AFTER_DAYS)  # type: ignore[operator]
            return (
                f"Python {self.newest} came out {self.days} days ago; the move from "
                f"{self.declared} is due on {due.isoformat()}."
            )
        if self.outcome == "due":
            return (
                f"Python {self.newest} came out {self.days} days ago; move from {self.declared} "
                f"before it has been out {OVERDUE_AFTER_DAYS} days."
            )
        return (
            f"Python {self.newest} came out {self.days} days ago and the repository still "
            f"declares {self.declared}: the move is overdue."
        )


def minor_key(minor: str) -> tuple[int, int]:
    major, _, rest = minor.partition(".")
    return int(major), int(rest)


def first_releases(releases: list[Release]) -> dict[str, datetime.date]:
    """Each minor's X.Y.0 release date, final releases only."""
    found = {}
    for release in releases:
        match = FIRST_RELEASE.match(release.name)
        if match and not release.pre_release:
            found[f"{match[1]}.{match[2]}"] = release.release_date.date()
    return found


def assess(declared: str, releases: list[Release], today: datetime.date) -> Assessment:
    minors = first_releases(releases)
    newer = [m for m in minors if minor_key(m) > minor_key(declared)]
    if not newer:
        return Assessment(declared=declared, newest=declared, released=None, outcome="current")
    newest = max(newer, key=minor_key)
    days = (today - minors[newest]).days
    outcome = (
        "overdue" if days >= OVERDUE_AFTER_DAYS else "due" if days >= DUE_AFTER_DAYS else "early"
    )
    return Assessment(
        declared=declared, newest=newest, released=minors[newest], outcome=outcome, days=days
    )


def issue_body(assessment: Assessment) -> str:
    new, old = assessment.newest, assessment.declared
    return f"""\
Python {new}.0 came out on {assessment.released}. The repository still ships Python {old}, \
and ships the newest stable minor by rule (ARC-2). Dependabot does not make this move \
(DEP-20); one pull request makes all of it:

- [ ] `uv sync --all-packages` and the backend tests pass on Python {new}: every compiled \
dependency publishes wheels for it
- [ ] `.python-version` says `{new}`
- [ ] every image moves to `python:{new}.x-…@sha256:…`, builder and runtime stages alike \
(`apps/gateway`, `deploy/glama`, `examples/*`)
- [ ] the CI jobs name `{new}`, and the backend matrix runs every minor from the \
`requires-python` floor up to `{new}`
- [ ] ARC-2 in `openspec/specs/architecture/spec.md` names `{new}` as the shipped version

From {OVERDUE_AFTER_DAYS} days after the release, the weekly Python release watch fails until \
this lands.
"""


def fetch_releases() -> list[Release]:
    request = urllib.request.Request(RELEASES_URL, headers={"Accept": "application/json"})
    with urllib.request.urlopen(request, timeout=60) as response:
        return [Release.model_validate(item) for item in json.load(response)]


def open_issue(assessment: Assessment) -> str:
    """Opens the move issue unless one with its title is open; says which."""
    listed = subprocess.run(
        [
            "gh",
            "issue",
            "list",
            "--state",
            "open",
            "--search",
            f'in:title "{assessment.issue_title}"',
            "--json",
            "number,title",
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    for issue in json.loads(listed.stdout):
        if issue["title"] == assessment.issue_title:
            return f"issue #{issue['number']} is open"
    created = subprocess.run(
        [
            "gh",
            "issue",
            "create",
            "--title",
            assessment.issue_title,
            "--body",
            issue_body(assessment),
            "--label",
            "dependencies",
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    return f"opened {created.stdout.strip()}"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--open-issue", action="store_true", help="open the move issue once it is due"
    )
    args = parser.parse_args()
    declared = (ROOT / ".python-version").read_text().strip()
    try:
        releases = fetch_releases()
    except (OSError, ValueError, ValidationError) as error:
        sys.stderr.write(f"DEP-20: could not read the Python release list: {error}\n")
        return 2
    assessment = assess(declared, releases, datetime.date.today())
    sys.stdout.write(assessment.summary() + "\n")
    if args.open_issue and assessment.outcome in ("due", "overdue"):
        sys.stdout.write(open_issue(assessment) + "\n")
    return 1 if assessment.outcome == "overdue" else 0


if __name__ == "__main__":
    sys.exit(main())
