# Proposal

## Why

bundlemcp can deactivate a user but never remove one, so every person who ever signed in stays in the user list for
good. A deployment whose application layer signs up throwaway test people on every release collects hundreds of
records nobody needs, and nothing can clear them. Operators also have no way to make the gateway
forget someone who has left.

Deactivation was never meant for this. It exists to **keep a person out**: users are created at sign-in from the
identity provider, so a deleted record would simply come back at the person's next login. AUTH-20 therefore made
deactivation sticky, a flag on the user record that survives re-login (change `complete-admin-auth`), and that flag
needs the record to stay. Deletion is the opposite operation, and the two must not be confused: deleting **forgets** a
person and does not keep them out.

## What Changes

- **Delete a user (new, AUTH-41).** An admin or a service key with full access can delete a user. The gateway first
  revokes everything deactivation revokes (sessions, OAuth tokens, consents, upstream connections), then removes the
  user and everything that belongs only to them. Audit records stay, but no longer name the user. The deletion itself
  writes a management audit record, `user.deleted`, naming who deleted and, in a new `target_user_id` field, the id of
  the user deleted (an id only, no email or name).
- **Deletion does not keep anyone out, and says so.** If the person can still sign in at the identity provider, their
  next login creates a new user with a new id and no consents, connections or history. The API description, the admin
  UI and the docs state this, and point to deactivation for keeping someone out.
- **An admin cannot delete their own user** through their own session, so nobody locks out the session they are using
  by accident.
- **Admin UI (UI-18).** A *Delete* action on the *Users* page, behind a confirmation that names the user and explains
  the difference from *Deactivate*.
- **Docs** gain a section contrasting deactivation and deletion and when to use each.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `auth`: adds AUTH-41 (user deletion); AUTH-20's text gains a cross-reference saying deletion does not survive
  re-login.
- `management`: MGMT-7 lists the delete route beside the other user actions.
- `admin-ui`: adds UI-18 (delete action with an explaining confirmation).
- `operations`: OPS-18 lets a management record name the user it acted on (`target_user_id`), and says what the tool
  actions already record (server and tool names).

## Impact

- **API:** new `DELETE /api/v1/users/{id}`; OpenAPI regenerates.
- **Schema:** migration 0021 adds the nullable `audit_records.target_user_id` (no foreign key, so it outlives the
  user); `AuditRecordRead` and the CSV export carry it.
- **Code:** `UserService.delete`, the user repository's delete (consents, tokens, authorization codes and upstream
  tokens already cascade in Postgres; the in-memory repositories must match), `UserController`, `users.vue`.
- **Docs:** `docs/manage/users.md`, `docs/integrate/management-api.md`.
- **ADR:** `docs/adr/0072-deleting-a-user-forgets-it-deactivating-keeps-it-out.md`.
- **Downstream:** an application layer that tears down its test accounts after a smoke run needs this route.
