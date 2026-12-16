# Tasks

## 1. Gateway: deleting a user

- [x] 1.1 Application contract: `UserRepository.delete(user)` removes the user, their consents, OAuth tokens,
      authorization codes and upstream tokens, and clears them from audit records (design D2). Postgres adapter relies
      on the existing foreign keys; the in-memory adapter does the same removals. Verify: a contract test in
      `tests/infrastructure/` on memory and SQLite, citing AUTH-41, for a user with every kind of dependent and an audit
      record; other users' rows untouched.
- [x] 1.2 Audit target (design D6): `target_user_id` on the audit record entity, row and `AuditRecordRead`, the
      audit filter and the CSV export; migration `0021` adds the nullable column without a foreign key, downgrade drops
      it. Verify: a migration test upgrading and downgrading on SQLite; an API test citing OPS-18 filtering by
      `target_user_id`; `npm run openapi`.
- [x] 1.3 `UserService.delete(user_id, actor)`: 404 for an unknown user, 409 for the actor's own user, deactivation's
      revocations, a `user.deleted` management record with the actor and `target_user_id`, then the delete, one commit
      (design D1, D3, D6). Verify: use-case tests on the fakes citing AUTH-41: grants gone, the record written, own user
      refused, unknown user 404, nothing changed when the delete fails.
- [x] 1.4 `DELETE /api/v1/users/{id}` in `UserController` (full access, 204), passing the principal; the route
      description says deletion does not keep a person out and names `:deactivate`. Verify: API tests citing AUTH-41 and
      MGMT-7: admin and service key delete, a scoped key without full access gets 403, own user 409, a deleted user's
      token stops authenticating, a `user.deleted` record names the deleter and the deleted id, the user's earlier
      tool-call records remain with no user.
- [x] 1.5 Sign-in after deletion: a test through the OIDC login path that a deleted user's next sign-in creates a new
      user with a different id, and that a deactivated user's is refused. Verify: test citing AUTH-41 and AUTH-20.
- [x] 1.6 `cd apps/web && npm run openapi`. Verify: `openapi.json` and `types/api.d.ts` show the route and its
      description.

## 2. Admin UI and docs

- [x] 2.1 *Delete* on each row of the *Users* page except the admin's own, with a confirmation modal that names the
      user, explains the difference from deactivation and offers *Deactivate* instead; after deleting, invalidate
      `users` (design D4). Verify: `npm run typecheck`, and 2.2.
- [x] 2.2 E2E test `E2E-53` in `apps/web/tests/users.spec.ts`, registered in `tests/spec-map.json` (UI-18, AUTH-41):
      the dev realm's non-admin user signs in, the admin opens *Delete*, sees the explanation, cancels (still listed),
      deletes (gone, URL state kept), the user signs in again and is listed as a new user; the admin's own row has no
      *Delete*. Regenerate `tests/TESTMAP.md`. Verify: `npm run test:ui` in CI.
- [x] 2.3 Docs: in `docs/manage/users.md`, a section "Deactivate or delete" with a side-by-side table (what is revoked,
      whether the record stays, what happens at the next sign-in, when to use which) and the delete `curl`;
      the route in `docs/integrate/management-api.md`. Verify: `python3 tools/check_docs_links.py`, rumdl.
- [x] 2.4 ADR `docs/adr/0072-deleting-a-user-forgets-it-deactivating-keeps-it-out.md` (MADR) and its line in
      `docs/adr/README.md` and `docs/arc42/09-architecture-decisions.md` (design D5); `user.deleted` and
      `target_user_id` in `docs/manage/audit.md`. Verify: `python3 tools/check_adr_graph.py`.

## 3. Gates

- [ ] 3.1 Run `uv run pytest -q`, `uv run ruff check .`, `uv run rumdl check .`, `uv run lint-imports`, the four
      `tools/check_*.py` scripts, `python3 tools/check_spec_ids.py` and `openspec validate --all --strict`; in
      `apps/web`, `npm run openapi` (no diff after 1.6), `npm run typecheck`, `npm test` and `npm run test:ui`. Verify:
      all green.
