# Tasks

## 1. API

- [x] 1.1 `ToolVersionRef` and `ToolAcknowledgeAll` request DTOs (application schemas), names unique, 1 to 500 tools.
      Verify: unit tests for the validation.
- [x] 1.2 `ToolHistoryService.acknowledge_all(server_name, tools, principal)` (design D1): all or nothing, not found
      and conflict naming the tool, one audit record per approved tool, skipped when not changed, one invalidation.
      Verify: application tests on the fakes citing UPS-50 (approve two, conflict, unknown, unnamed stays changed,
      awaiting approval served, already approved skipped without a record).
- [x] 1.3 Route `POST /api/v1/upstreams/{name}/tools:acknowledge` in `ServerController`, `upstreams:write`. Verify:
      API tests citing UPS-50 (service key approves, read-only key 403, 409 and 404 bodies, audit records) and
      `npm run openapi`.

## 2. Admin UI

- [x] 2.1 *Approve all (n)* and its confirmation modal in `UpstreamToolsCard.vue` (design D2). Verify: typecheck and
      vitest.
- [x] 2.2 E2E-54 citing UI-19: a server with two changed tools, one breaking; *Approve all* lists both and marks the
      breaking one; cancel keeps the badges; confirm clears them and the button. Verify: the Playwright test, spec-map
      and `npm run test:map`.

## 3. Docs

- [x] 3.1 *Changed tools* in `docs/manage/servers.md`: approving all of a server's changes, why there is no approval
      across servers, and the route in its route table. Verify: the docs checks.

## 4. Gates

- [x] 4.1 `uv run pytest -q`, `uv run ruff check .`, `uv run rumdl check .`, `uv run lint-imports`, the four
      `tools/check_*.py` scripts, `cd apps/web && npm run openapi`, `python3 tools/check_spec_ids.py`,
      `openspec validate --all --strict`. Verify: all green.
