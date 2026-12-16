# ADR-0072: Deleting a user forgets it; deactivating keeps it out

**Status:** accepted · **Date:** 2026-12-16

## Context

Users are provisioned just in time: the first sign-in through the identity provider creates the user, looked up by
issuer and subject. The gateway could deactivate a user but never remove one, so every person who ever signed in,
throwaway test accounts included, stayed in the user list for good, and nothing could make the gateway forget someone.

Deactivation (AUTH-20) is sticky because the user row remembers it: a deactivated person who signs in again is refused.
Removing the row would also remove that memory, so a deleted person who can still sign in comes straight back.

## Decision drivers

- An operator can make the gateway forget a person, and clear accounts nobody needs.
- Nobody mistakes forgetting a person for keeping them out.
- "Who removed which user, when" stays answerable without keeping personal data about the user.
- The in-memory store, which use-case tests run on, behaves like Postgres.

## Decision

- **Two actions with opposite purposes.** Deactivation keeps a person out and keeps their record. Deletion removes the
  record and everything only that user owns, and does not keep anyone out: the next sign-in provisions a new user with a
  new id. The route description, the admin app's confirmation and the docs all say so, and the confirmation offers
  *Deactivate instead*.
- **Deletion first revokes what deactivation revokes**, through the same calls, then removes the user in the same unit
  of work. Postgres foreign keys already remove consents, OAuth tokens, authorization codes and upstream tokens, and
  clear the user from audit records; the user repository contract states this cascade, and the in-memory repository
  carries it out.
- **The deletion record names the user it removed, by id only.** Audit records gain `target_user_id`, without a foreign
  key, so the `user.deleted` record keeps the deleted id beside the actor. No email, name or subject is copied.
- **An admin cannot delete the user of their own session** (409). Service keys have no user and are never refused.

## Alternatives considered

- **A soft-delete flag.** The row would stay, which is what deletion is meant to end.
- **Delete and block in one step.** Blocking needs a record of the person, which is deactivation; an operator who wants
  both deactivates.
- **Copy the email or subject onto the deletion record.** It would keep the personal data deletion removes.
- **Require deactivation before deletion.** An extra call that adds nothing: the revocations run anyway.

## Consequences

- A deleted person who signs in again starts over: no consents, connections or history, and a new `X-MCP-User` unless
  `BUNDLEMCP_IDENTITY_SUBJECT` is `oidc`.
- A deleted user's tool calls stay in the audit log without a caller; only the deletion record still names their id.
- Migration 0021 adds the nullable `audit_records.target_user_id`.
