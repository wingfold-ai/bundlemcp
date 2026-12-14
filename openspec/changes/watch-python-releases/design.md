# Design: Python release watch

## Source of truth

python.org's own release API (`/api/v2/downloads/release/?is_published=true&pre_release=false`) lists every published
final release with its date. A minor's release date is that of its `X.Y.0`. A first-party source needs no key and
cannot lag behind the release itself.

## Thresholds

| Days since `X.Y.0` | Outcome |
|---|---|
| under 30 | passes; says when the move becomes due |
| 30 to 119 | opens the issue unless one titled `Move to Python X.Y` is open; passes |
| 120 and more | as above, and the run fails |

30 days is about how long the compiled dependencies (asyncpg, cryptography, pydantic-core) take to publish wheels; 120
days fails the scheduled run, which GitHub reports to the maintainers, while the old minor still has years of security
fixes. Only the scheduled workflow fails: CI on pull requests stays hermetic and never depends on python.org.

## Shape

`tools/check_python_release.py` separates the decision (`assess`, a pure function over the declared version, the
release list and today's date) from fetching and from opening the issue (`--open-issue`, through `gh`), so the tests
run on a recorded release list. Without `--open-issue` it only reports, for running by hand.

## Dependabot

`version-update:semver-minor` and `semver-major` are ignored for `python` in the Docker ecosystem. A pre-release of the
next minor is a minor update, so the same rule keeps alphas and release candidates out.
