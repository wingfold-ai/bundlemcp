# Spec Delta

## MODIFIED Requirements

### Requirement: AUTH-20 Deprovisioning
Admin sessions SHALL have a max age forcing periodic re-login (IdP re-check). An admin (or the management API) can
**deactivate a user**, which immediately ends their browser sessions (every request re-checks that the user is
active) and revokes their issued OAuth tokens ([auth](../auth/spec.md)), consents and
upstream OAuth tokens ([upstreams](../upstreams/spec.md)). A deactivated user stays
deactivated when they sign in at the IdP again: the admin login and the OAuth authorize flow refuse them, until an
admin reactivates the user. Reactivation restores no token, consent or upstream connection. A user deleted or disabled
at the IdP thus loses access at the latest when their session/token lifetimes force renewal — and immediately when
deactivated here. Deactivation keeps the user record, because the record is what remembers that the person is kept out;
deleting a user ([AUTH-41](../auth/spec.md)) does not keep anyone out.

#### Scenario: Deactivation logs out and revokes
- **WHEN** an admin deactivates a signed-in user
- **THEN** that user's next management API request answers 401
- **AND** their OAuth access and refresh tokens no longer authenticate and their consents are revoked

#### Scenario: Deactivation removes upstream connections
- **GIVEN** a user connected to a `per_user` upstream and the only user so connected
- **WHEN** an admin deactivates that user
- **THEN** the user's upstream OAuth tokens are gone, and the next discovery of that upstream reports "upstream not
  connected" instead of borrowing the deactivated user's token

#### Scenario: Re-login does not reactivate
- **GIVEN** a deactivated user whose IdP account is still active
- **WHEN** they complete the IdP login, through the admin login or an OAuth authorize flow
- **THEN** no session is created and no code is issued, the user sees that their account is deactivated, and the user
  remains deactivated

#### Scenario: Explicit reactivation
- **WHEN** an admin calls `POST /api/v1/users/{user_id}:activate` for a deactivated user
- **THEN** the user can sign in again, and must re-consent and reconnect upstream accounts

## ADDED Requirements

### Requirement: AUTH-41 Deleting a user
An admin or a full-access service key SHALL be able to delete a user. Deleting SHALL first revoke everything
deactivation revokes ([AUTH-20](../auth/spec.md)): browser sessions, issued OAuth tokens and codes, consents and
upstream OAuth connections. It SHALL then remove the user and everything that belongs only to them, so the user no
longer appears in any listing or lookup. Audit records SHALL be kept and no longer name the user; the deletion itself
SHALL write a management audit record `user.deleted` naming who deleted and the deleted user's id, and nothing else
about them ([OPS-18](../operations/spec.md)). Deleting SHALL NOT keep the person out: if they can still sign in at the
identity provider, their next sign-in creates a new user, with a new id and no consents, connections or history from the
deleted one. The route's description SHALL say so and name deactivation as the way to keep someone out. An admin SHALL
NOT be able to delete the user of the session they are using. Deleting a user that does not exist SHALL answer not
found.

#### Scenario: Deleting a user removes them and their grants
- **GIVEN** a user with an active consent, an OAuth token and an upstream connection
- **WHEN** an admin deletes the user
- **THEN** the user is absent from the user list and from a lookup by id, the token no longer authenticates, and the
  consent and upstream connection are gone

#### Scenario: Audit history outlives the user
- **GIVEN** audit records of tool calls the user made
- **WHEN** the user is deleted
- **THEN** those records are still listed and name no user, and a `user.deleted` management record names the admin or
  key that deleted and the deleted user's id, with no email or name

#### Scenario: Deletion does not keep a person out
- **GIVEN** a deleted user whose account at the identity provider is still active
- **WHEN** they sign in again
- **THEN** they are let in as a new user with a different id, and nothing of the deleted user comes back

#### Scenario: Deactivation keeps a person out, deletion does not
- **GIVEN** two users who can both still sign in at the identity provider, one deactivated and one deleted
- **WHEN** both sign in again
- **THEN** the deactivated one is refused and the deleted one is let in as a new user

#### Scenario: Not one's own user
- **WHEN** a signed-in admin asks to delete the user of their own session
- **THEN** the request is refused as a conflict and nothing changes

#### Scenario: Unknown user
- **WHEN** an admin deletes a user id that does not exist, or was already deleted
- **THEN** the answer is not found
