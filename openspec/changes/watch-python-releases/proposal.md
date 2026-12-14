# Proposal: Move to a new Python minor on purpose, and never forget it

## Why

Dependabot offered `python:3.16.0a2` for the Glama image (#274): an alpha, and for one image only. A Python minor
moves `.python-version`, every image and the CI matrix together, and only once the compiled dependencies publish wheels
for it; an update tool can do none of that, so its pull request can only fail the runtime-version test. Ignoring those
updates alone would let the repository stay on an old minor unnoticed, which breaks the rule that it ships the latest
stable Python ([ARC-2](../../specs/architecture/spec.md)).

## What Changes

- Dependabot no longer offers Python minor or major updates for the images; patch releases and digest updates still
  arrive.
- A weekly workflow, `python-release-watch.yml`, asks python.org for the newest stable minor. Once one newer than
  `.python-version` has been out for 30 days, it opens an issue with the checklist for the move; once it has been out
  for 120 days, the run fails until the move lands.
- `tools/check_python_release.py` holds the decision, so it is tested without the network and can be run by hand.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `deployment`: DEP-20 (new) — Python minor versions are moved on purpose, prompted by the release watch.

## Impact

- `.github/dependabot.yml`, `.github/workflows/python-release-watch.yml`, `tools/check_python_release.py`, its test,
  `CONTRIBUTING.md`, `docs/arc42/07-deployment-view.md`.
- The workflow needs `issues: write`; it opens at most one issue per Python minor.
