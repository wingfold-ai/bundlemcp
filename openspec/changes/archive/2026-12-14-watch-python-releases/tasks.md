# Tasks

## 1. Stop minor updates (DEP-20)

- [x] 1.1 Ignore Python minor and major updates for the images in `.github/dependabot.yml`.

## 2. Release watch (DEP-20)

- [x] 2.1 `tools/check_python_release.py`: fetch the release list, assess it against `.python-version`, report, and
  with `--open-issue` open the move issue unless one is open; exit 1 when overdue, 2 when the list cannot be read.
- [x] 2.2 Tests over a recorded release list for each outcome, the issue body and the unreadable list.
- [x] 2.3 `.github/workflows/python-release-watch.yml`: weekly and on demand, `issues: write` only.

## 3. Documentation and verification

- [x] 3.1 Describe the rule and the watch in `CONTRIBUTING.md` and the deployment view.
- [x] 3.2 Run the gates: the full pytest suite, ruff, rumdl, `check_spec_ids.py` and `openspec validate --all --strict`.
