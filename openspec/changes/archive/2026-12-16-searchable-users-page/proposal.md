# Proposal

## Why

The admin UI's *Users* page asks the management API for one page of 100 users, oldest first, and has no way to load
more, search or narrow the list. A gateway with more than 100 users shows only the 100 oldest. Everyone who signed up
later is invisible, and so are their *Consents*, *Deactivate* and *Activate* actions. On a deployment with hundreds of
accounts, an admin looking for one person, for the newest signups or for the users of one identity provider has no
way to get there. On a deployment that runs smoke tests against it, the oldest 100 users are test accounts, so the
page shows none of the real users.

## What Changes

- **Search and filters on the users list.** `GET /api/v1/users` gains optional query parameters, all combined:
  - `q`: a case-insensitive part of the email or display name, or an exact user id or OIDC subject;
  - `issuer`: only users from this identity provider;
  - `is_admin`, `is_active`: by role and status;
  - `has_consents`: only users with (or without) an active OAuth consent, i.e. who connected a client;
  - `created_from`, `created_to`: signed up in this time range;
  - `sort`: `created` (oldest first, today's order and the default) or `-created` (newest first).

  `total` counts the matching users.
- **Login sources.** `GET /api/v1/users:issuers` lists every identity provider issuer with its number of users, for the
  filter's choices.
- **More on each user.** `UserRead` adds `issuer`, `subject` and `created_at`, so a list can show where and when a
  user signed up and an admin can match a user to an identity provider account.
- **The *Users* page** gets a search box, filters for login source, role, status, connected and sign-up dates, a sort
  choice, *Clear filters*, and a pager showing which users of how many match. It shows the login source and sign-up
  date per user. Search, filters, sort and page are part of the URL, so a reload or a shared link opens the same
  view. Changing the search or a filter returns to the first page. *Consents*, *Deactivate* and *Activate* work on
  every page and keep the view.

Other lists also load one fixed page: the audit log (100 newest records, with the total shown), a server's tools
(200), a bundle's prompts and resources (100 and 200), and API keys (500). They are out of scope; the pager this change
adds is built so they can use it later.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `management`: adds MGMT-24, user search, filters and sort on the users list, and the login-source list. MGMT-5's
  default order for users is unchanged.
- `admin-ui`: adds UI-17, the *Users* page is searchable, filterable and paginated. UI-1's page list is unchanged.

## Impact

- **API:** additive. New optional query parameters and one new read route; three new fields on `UserRead`. Existing
  clients see the same results. `apps/web/types/api.d.ts` and `openapi.json` are regenerated.
- **Code:** the user filter in the application layer, the filtered query in the Postgres user repository, the
  controller; in `apps/web`, the *Users* page, a reusable pager and filter bar, the users query keys.
- **Database:** no migration. Searching for part of an email scans the users table; see design.md for when an index
  is worth adding.
- **Tests:** unit and integration tests for each filter, sort and the issuer counts; a unit test for the page
  arithmetic; an end-to-end test of search, filters and paging.
- **No ADR:** no architectural decision is made or reversed.
