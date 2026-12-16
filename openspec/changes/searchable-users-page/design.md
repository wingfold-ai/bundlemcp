# Design

## Context

`apps/web/app/pages/users.vue` reads `GET /api/v1/users` with `offset: 0, limit: 100` and keeps only `.items`. The
response's `total` is thrown away, and the query key `users` is a constant. Every action (deactivate, activate,
revoke consent) invalidates `users`, which clears every cached key equal to `users` or starting with `users:`.

On the API side, the users route takes only paging. The repository orders by creation time, then id
([MGMT-5](../../specs/management/spec.md)). `UserRead` carries id, email, display name and the admin and active flags,
but not the issuer, subject or sign-up time, although the `users` table stores all three. The audit log already
filters through a Pydantic model bound to query parameters (`AuditFilter` plus `Depends`), and that is the pattern to
follow.

No list in the UI has a pager or a search box yet.

## Goals / Non-Goals

**Goals:**

- Any user reachable in a few steps: by a fragment of their email, by their identity provider subject, by recency or
  by login source.
- A pager and a URL-synced filter state that other list pages can adopt without changes.

**Non-Goals:**

- Excluding users by a pattern (for example "hide test accounts"). Search narrows; it does not exclude. Removing
  unwanted accounts is the operator's job, through deactivation or cleanup.
- Last sign-in time. bundlemcp does not record it today; adding it is a data model change of its own.
- Paging the other single-page lists (audit, tools, prompts, resources, API keys).

## Decisions

- **One filter model, `UserFilter`, in the application layer** (`application/management/user_filter.py`), bound to
  query parameters in the api layer exactly like `AuditFilter`. Fields: `q`, `issuer`, `is_admin`, `is_active`,
  `has_consents`, `created_from`, `created_to`, `sort` (an enum `created` / `-created`, default `created`). The
  repository contract gains `page(filter, offset, limit)`; the Postgres repository (infrastructure layer) turns it
  into one `WHERE` clause shared by the count and the page query, so `total` and `items` always agree.
- **`q` semantics.** Trimmed; blank means no search. It matches `email ILIKE '%q%'` or `display_name ILIKE '%q%'`,
  with `%`, `_` and `\` in `q` escaped so they match literally, or `oidc_sub = q`, or `id = q` when `q` parses as a
  UUID. Subject and id match exactly because they are opaque and an admin pastes them whole (for example a subject
  from a billing ledger or a log line). Rejected: full-text search, which brings ranking and language rules that a
  list of email addresses does not need.
- **`has_consents` is an `EXISTS` on active consents** (not revoked), the same set *Consents* shows. It answers
  "did this user connect a client" without a new column.
- **Login sources come from their own route,** `GET /api/v1/users:issuers`, returning `[{issuer, users}]` ordered by
  issuer. The colon form matches the other action routes and cannot collide with `users/{id}`. The UI shows each
  issuer's host and path (`auth.example.com/realms/users`) with its count. Rejected: deriving the choices from the
  loaded page, which misses issuers whose users are on other pages.
- **`UserRead` gains `issuer`, `subject`, `created_at`.** Read-only and admin-only, like the rest of the route. The
  OpenAPI types are regenerated.
- **Sort is limited to sign-up time, both directions.** Newest first is what an admin wants for new signups; oldest
  first stays the default so existing clients are unaffected. Rejected: sorting by email or name, which nobody asked
  for and which would need more indexes to stay fast.
- **No index in this change.** A leading-wildcard `ILIKE` scans the table; at thousands of users that takes
  milliseconds. If a deployment reaches hundreds of thousands, a `pg_trgm` GIN index on `email` and `display_name` is
  the follow-up (a migration plus the extension). The exact matches on `oidc_sub` and `id` use the existing unique
  indexes.
- **UI state lives in the URL query:** `q`, `issuer`, `role` (`admin` / `user`), `status` (`active` / `inactive`),
  `connected` (`yes` / `no`), `from`, `to`, `sort`, `page`. A composable `useListQuery` (`apps/web/app/composables`)
  reads and writes them with `router.replace`, so typing does not stack history entries. The search input is debounced
  (300 ms), and any change other than `page` resets the page to 1. The query key is
  `users:list:<serialised filter and offset>`, so actions keep invalidating `users` and refresh the current view.
- **Pager and filter bar are presentational components** (`ListPager.vue`, `UsersFilterBar.vue` in
  `apps/web/app/components`), with no API calls. The page arithmetic (offset, last page, clamping, the "51–100 of
  120" range) is a pure helper in `apps/web/app/utils/paging.ts`.
- **Page size 50**, the API's default. A page beyond the last, after a filter shrinks the result or from a stale link,
  clamps to the last page and rewrites the URL; a page below 1 or not a number shows page 1.

## Risks / Trade-offs

- [Rows shift across pages when users are added or removed between loads] → accepted: the order is stable, and the
  total and range are re-read on every load.
- [Search by part of an email scans the table] → fine at today's sizes; the trigram index is the named follow-up.
- [The email search could be read as an enumeration oracle] → the route already requires full access and returns
  every user anyway; search adds no exposure.
