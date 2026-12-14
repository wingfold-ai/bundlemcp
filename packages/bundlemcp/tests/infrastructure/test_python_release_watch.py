"""The Python release watch over a recorded python.org release list (DEP-20)."""

import datetime
import importlib.util
import pathlib
import sys

import yaml

ROOT = pathlib.Path(__file__).resolve().parents[4]
_spec = importlib.util.spec_from_file_location(
    "check_python_release", ROOT / "tools/check_python_release.py"
)
assert _spec is not None and _spec.loader is not None
watch = importlib.util.module_from_spec(_spec)
sys.modules["check_python_release"] = watch
_spec.loader.exec_module(watch)


def release(name: str, date: str, pre_release: bool = False):
    return watch.Release(
        name=name, release_date=f"{date}T12:00:00Z", pre_release=pre_release, slug="x"
    )


# python.org lists finals only when asked to, but the check does not rely on it
RELEASES = [
    release("Python 3.14.0", "2025-10-07"),
    release("Python 3.15.0", "2026-10-09"),
    release("Python 3.15.3", "2026-12-08"),
    release("Python 3.16.0a2", "2026-11-20", pre_release=True),
    release("Python 3.16.0", "2027-10-07"),
    release("Python 3.16.1", "2027-11-02"),
    release("Python 2.7.18", "2020-04-20"),
]


def on(date: str, releases=RELEASES):
    return watch.assess("3.15", releases, datetime.date.fromisoformat(date))


def test_dep20_nothing_newer_is_current():
    """DEP-20: with only the declared minor released, nothing is due."""
    assessment = on("2026-12-14", RELEASES[:4])
    assert assessment.outcome == "current"
    assert "nothing to move" in assessment.summary()


def test_dep20_a_pre_release_never_counts():
    """DEP-20: an alpha of the next minor does not make a move due."""
    alpha_only = [*RELEASES[:4], release("Python 3.16.0", "2027-01-01", pre_release=True)]
    assert on("2027-12-01", alpha_only).outcome == "current"


def test_dep20_too_early_says_when_the_move_is_due():
    """DEP-20: ten days after the release, the check passes and names the due date."""
    assessment = on("2027-10-17")
    assert (assessment.outcome, assessment.newest, assessment.days) == ("early", "3.16", 10)
    assert "2027-11-06" in assessment.summary()


def test_dep20_due_after_thirty_days():
    """DEP-20: 30 days after the X.Y.0 release, the move is due."""
    assert on("2027-11-05").outcome == "early"
    assert on("2027-11-06").outcome == "due"


def test_dep20_overdue_after_120_days():
    """DEP-20: from 120 days on, the move is overdue."""
    assert on("2028-02-03").outcome == "due"
    assessment = on("2028-02-04")
    assert assessment.outcome == "overdue"
    assert "3.16" in assessment.summary() and "120 days" in assessment.summary()


def test_dep20_the_newest_of_several_newer_minors_is_named():
    """DEP-20: when two minors are ahead, the issue names the newest."""
    ahead = [*RELEASES, release("Python 3.17.0", "2028-10-05")]
    assessment = on("2028-12-01", ahead)
    assert (assessment.newest, assessment.issue_title) == ("3.17", "Move to Python 3.17")


def test_dep20_issue_lists_every_step_of_the_move():
    """DEP-20: the issue names .python-version, the images, CI and ARC-2."""
    body = watch.issue_body(on("2027-11-10"))
    for step in (".python-version", "apps/gateway", "deploy/glama", "CI jobs", "ARC-2", "wheels"):
        assert step in body
    assert "2027-10-07" in body


def test_dep20_release_list_tolerates_unknown_fields():
    """DEP-20: python.org may add fields; the release list still reads."""
    item = {
        "name": "Python 3.15.0",
        "release_date": "2026-10-09T10:00:00Z",
        "pre_release": False,
        "is_latest": False,
        "resource_uri": "https://www.python.org/api/v2/downloads/release/1/",
    }
    assert watch.Release.model_validate(item).release_date.date() == datetime.date(2026, 10, 9)


def test_dep20_dependabot_ignores_python_minor_and_major_updates():
    """DEP-20: the image updates leave Python minors and majors (and their alphas) alone."""
    config = yaml.safe_load((ROOT / ".github/dependabot.yml").read_text())
    docker = next(u for u in config["updates"] if u["package-ecosystem"] == "docker")
    ignored = {
        kind
        for rule in docker.get("ignore", [])
        if rule["dependency-name"] == "python"
        for kind in rule.get("update-types", [])
    }
    assert {"version-update:semver-minor", "version-update:semver-major"} <= ignored
    assert "version-update:semver-patch" not in ignored


def test_dep20_the_watch_runs_weekly_and_may_open_issues():
    """DEP-20: the workflow runs on a schedule and on demand, with issue rights only."""
    workflow = yaml.safe_load((ROOT / ".github/workflows/python-release-watch.yml").read_text())
    triggers = workflow[True]  # YAML 1.1 reads the key `on` as True
    assert "schedule" in triggers and "workflow_dispatch" in triggers
    assert workflow["permissions"] == {"contents": "read", "issues": "write"}
    steps = " ".join(str(s.get("run", "")) for s in workflow["jobs"]["watch"]["steps"])
    assert "tools/check_python_release.py --open-issue" in steps
