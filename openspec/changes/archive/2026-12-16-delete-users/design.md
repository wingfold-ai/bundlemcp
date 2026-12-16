# Design

## Context

Users are provisioned just in time: `UserProvisioningService` looks a sign-in up by issuer and subject and creates the
user if none exists. That is why AUTH-20 keeps deactivation as a flag on the user row: the row is what remembers that
a person is kept out, and without it the next sign-in would create them again (see proposal.md, Why).

Everything a user owns already hangs off the user row. In Postgres, consents, OAuth access tokens, authorization codes
and upstream OAuth tokens reference `users.id` with `ON DELETE CASCADE`, and audit records with `ON DELETE SET NULL`
(their docstring: nullable keys let a record outlive the user). Admin sessions live in Valkey, but every request
re-reads the user (`AdminSessionService`, `AuthService`, introspection) and treats a missing user like an inactive one.
`UserService.deactivate` already revokes tokens, consents and upstream tokens in one unit of work. The in-memory
repositories have no cascades.

## Goals / Non-Goals

**Goals:**

- One delete that removes a user and what only they own, the same way on Postgres and the in-memory store.
- Make the difference from deactivation unmistakable wherever an admin meets it: route description, UI, docs, ADR.

**Non-Goals:**

- Blocking a deleted person's return (that is deactivation), or deleting and blocking in one step.
- Deleting many users at once; callers loop.
- Removing the user at the identity provider; bundlemcp never writes to it.
- Changing what audit records store (no denormalised email or subject on them).

## Decisions

### D1 Delete = deactivation's revocations, then the row, in one unit of work

`UserService.delete(user_id, actor)` (application layer) loads the user (404 if missing), refuses the actor's own user
(D3), runs the same revocations as `deactivate` (token revocation, consent revocation, upstream token deletion), writes
the `user.deleted` record (D6), then deletes the user through the repository, and commits once.

**Why:** the revocations are the same calls as deactivation, so the two paths cannot drift apart on what a user loses,
and the in-memory store gets the same end state as Postgres even before its cascade runs. No cache needs telling:
OAuth tokens and admin sessions are checked against the database on every request, and a missing user is treated like
an inactive one, so the next request of the deleted user fails on any replica. One commit means a failure leaves the
user exactly as before.

**Alternatives:** require the user to be deactivated first (an extra call that adds nothing: the revocations run
anyway); a soft delete flag (the row would remain, which is the problem being solved).

### D2 The repository contract owns the cascade

`UserRepository.delete(user)` (application contract) is specified as: remove the user, the consents, tokens,
authorization codes and upstream tokens that reference them, and clear them from audit records. The Postgres adapter
(infrastructure) relies on the existing foreign keys; the in-memory adapter does the same removals and clears
`user_id` on its audit records. A contract test runs both, like the user search contract.

**Why:** the in-memory store is what use-case tests run on (CLAUDE.md); without the same cascade, a service test would
pass while leaving dangling consents. Putting the cascade in the contract keeps the service free of storage detail.

**Alternatives:** explicit deletes of each dependent from the service (duplicates what Postgres already does and needs
new delete methods on four repositories); no in-memory cascade (fakes would diverge from Postgres).

### D3 Not one's own user

The controller passes the `Principal`, as the API key routes do. If the principal is an admin session whose user is
the target, the service raises a conflict (409) with a message saying an admin cannot delete their own user. Service
keys have no user and are never refused for this.

**Why:** deleting the session's own user ends the session at once and leaves the admin mid-action. The person could
sign in again and come back as a new user, so this is about surprise, not a hard lock-out.

### D4 Route and UI

`DELETE /api/v1/users/{id}`, full access, 204 (api layer, `UserController`). Its OpenAPI description states that
deletion does not keep a person out and names `:deactivate` for that. The *Users* page gets *Delete* in each row except
the admin's own (known from `/api/v1/me`). A confirmation modal names the user, explains the difference, and offers
*Deactivate* as its other button; *Cancel* sends nothing. After deleting, the page invalidates `users`, so the list
refreshes in place and keeps its URL state (UI-17).

**Alternatives:** a typed-name confirmation like *Delete upstream* in `DangerZoneCard` (too heavy for a row action
operators may repeat; the explanation is what matters).

### D5 ADR 0072

`docs/adr/0072-deleting-a-user-forgets-it-deactivating-keeps-it-out.md` records why both exist: just-in-time
provisioning makes a deleted user come back at the next sign-in, so only deactivation can keep someone out, and only
deletion can make the gateway forget someone.

### D6 The deletion record names the user it removed, by id only

Audit records gain a nullable `target_user_id`: the user a management action acted on. It has no foreign key, so it
survives the delete, and it is the only place the deleted id remains. `user.deleted` sets it; the acting admin's
`user_id` or the key's `api_key_id` says who deleted. The audit listing filters by it, and the API read and the CSV
export carry it.

**Why:** "who deleted which user, when" must stay answerable, and a random id re-identifies nobody once the user and the
links from earlier records are gone. No email, name or subject is copied, so the gateway still forgets the person.

**Alternatives:** no target (the log could not say which user went); storing the email on the record (keeps the personal
data deletion is meant to remove); reusing `user_id` (it means the actor everywhere else).

## Risks / Trade-offs

- [An admin deletes a user meaning to block them] → the confirmation and the route description say it does not block
  and offer *Deactivate*; the docs table puts the two side by side.
- [Audit records of a deleted user can no longer be attributed] → intended (the gateway forgets them); the deletion's
  own management record names who deleted, at what time. An operator who needs attribution keeps the user deactivated
  instead.
- [A request in flight from the deleted user] → it was authenticated before the commit; its next request finds no user
  and gets 401, exactly as after deactivation.
- [Upstream servers keyed by the old user id] → a returning person gets a new id, so per-user state at upstreams keyed
  by `X-MCP-User` does not carry over. With `BUNDLEMCP_IDENTITY_SUBJECT=oidc` the subject is stable and it does; the
  docs say so.

## Migration Plan

The foreign keys already cascade. Migration 0021 adds the nullable `audit_records.target_user_id`; its downgrade drops
it. Deploy as usual; rollback removes the route, the button and the column.
