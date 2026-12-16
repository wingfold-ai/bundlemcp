# Tasks

## 1. API: filters, sort and login sources

- [x] 1.1 `UserFilter` in `application/management/user_filter.py` (fields, `sort` enum, `q` trimmed to `None` when
      blank) and the repository contract `page(filter, offset, limit)` plus `issuer_counts()`. Verify: unit tests for
      the model's parsing and defaults, named after MGMT-24.
- [x] 1.2 Postgres user repository: one condition built from the filter, shared by count and page; `ILIKE` with `%`,
      `_` and `\` escaped; exact `oidc_sub` and UUID `id` matches; `EXISTS` on active consents; both sort directions
      with `id` as tie-breaker; `issuer_counts()` grouped and ordered by issuer. Verify: integration tests against
      Postgres for each filter, their combination, both sorts, a `q` containing `%` and `_`, and the counts.
- [x] 1.3 Controller: `GET /api/v1/users` takes `UserFilterQuery` with the page; `GET /api/v1/users:issuers` returns
      `list[UserIssuerRead]`; both with full access. `UserRead` gains `issuer`, `subject`, `created_at`. Verify: API
      tests for the scenarios in the management delta spec, including 422 for an unknown `sort` and a malformed time,
      and that the default listing is unchanged.
- [x] 1.4 Regenerate the OpenAPI document and types: `cd apps/web && npm run openapi`. Verify: `types/api.d.ts` shows
      the new parameters, route and fields; `npm run typecheck` clean.

## 2. UI: pager, filters and the *Users* page

- [x] 2.1 `apps/web/app/utils/paging.ts`: offset from page, last page (at least 1), clamping, the shown range ("51–100
      of 120", "0 of 0" when empty). Verify: `apps/web/unit/utils/paging.test.ts`, named after UI-17, for 0, 1, 50, 51
      and 120 users and pages 0, 1, 3 and 99.
- [x] 2.2 `useListQuery` composable: reads and writes the URL query with `router.replace`, resets `page` when anything
      else changes, serialises a stable query key. Verify: unit test for reset and serialisation.
- [x] 2.3 `ListPager.vue` and `UsersFilterBar.vue`: presentational, with stable `data-testid`s (search, each filter,
      sort, *Clear filters*, pager controls and range). The login-source filter loads `users:issuers` and shows host
      and path with counts. Verify: covered by 2.5; `npm run typecheck` clean.
- [x] 2.4 `apps/web/app/pages/users.vue`: wire filter bar, pager and list; debounce search by 300 ms; add the login
      source and signed-up columns; clamp an out-of-range page once `total` is known; actions keep invalidating
      `users`. Verify: 2.5.
- [x] 2.5 End-to-end tests in `apps/web/tests/users.spec.ts`, a new E2E code in `tests/spec-map.json` citing UI-17:
      with `page.route` serving fabricated users (120, two issuers, mixed status), assert search narrows and shows the
      count, the login-source filter lists both issuers with counts, newest first puts the newest user first, the
      last page reads "101–120 of 120", a reload keeps search, filter and page, *Clear filters* restores the full list,
      and a deactivate on page 3 keeps page and filter. E2E-09 and E2E-23 still pass against the real API.
- [x] 2.6 Docs: where the docs site shows or describes the *Users* page, regenerate the screenshot
      (`npm run docs:screenshots`) and describe search and filters; document the new query parameters where the
      management API's routes are described. Verify: `python3 tools/check_docs_links.py`.

## 3. Gates

- [x] 3.1 Run `uv run pytest -q`, `uv run ruff check .`, `uv run rumdl check .`, `uv run lint-imports`, the four
      `tools/check_*.py` scripts, `python3 tools/check_spec_ids.py` and `openspec validate --all --strict`; in
      `apps/web`, `npm run openapi` (no diff after 1.4), `npm run typecheck`, `npm test` and `npm run test:ui`. Verify:
      all green.
