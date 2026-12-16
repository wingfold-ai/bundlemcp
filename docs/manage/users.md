---
description: "How users appear in bundlemcp when they first sign in through your identity provider, who is an admin,
  and how to deactivate or delete users or revoke consents."
---

# Users and consents

Users are not created in bundlemcp. They appear the first time someone signs in through the identity provider, whether
to reach the admin UI or to authorise a connector such as claude.ai. One human is one user, whichever way they arrived.

## What a user record holds

| Field | Meaning |
|---|---|
| `email`, `display_name` | Claims from the identity provider at the last login. |
| `is_admin` | Whether a verified email matched `BUNDLEMCP_ADMIN_EMAILS`, or the admin claim carried the admin value, at the most recent login. |
| `is_active` | Whether the user may authenticate at all. |
| `issuer`, `subject` | The identity provider the user signed in with, and their subject there. |
| `created_at` | When the user was first provisioned. |

The user's id is the `sub` that upstream servers see in `X-MCP-User`, that the metering hook receives, and that the
introspection route reports. It is stable for the lifetime of the gateway's database. The identity provider's issuer and
subject are stable beyond it, across a rebuild or restore, so they are reported too: as `oidc_issuer` / `oidc_sub` to
the metering hook, as `oidc_iss` / `oidc_sub` by introspection, and in `X-MCP-User` when
`BUNDLEMCP_IDENTITY_SUBJECT=oidc`.

`GET /api/v1/users` lists users; the UI page is **Users**.

## Finding users

A gateway that has been running for a while holds many users, so the **Users** page lists them 50 at a time and says
which of how many it shows. Above the list are a search box and filters:

| Control | Shows |
|---|---|
| Search | Users whose email or display name contains the text, ignoring case, or whose user id or identity provider subject is exactly the text. |
| Login source | Users from one identity provider, listed with how many users each has. |
| Role | Admins or everyone else. |
| Status | Active or deactivated users. |
| Connected a client | Users who hold at least one OAuth consent, or none. |
| Signed up from, until | Users first provisioned on or between these days. |
| Order | Oldest or newest first. |

The search, filters, order and page are part of the page's address, so a reload or a link shows the same view.
*Clear filters* returns to the whole list.

The API takes the same narrowing as query parameters of `GET /api/v1/users`, beside `offset` and `limit`: `q`, `issuer`,
`is_admin`, `is_active`, `has_consents`, `created_from` and `created_to` (ISO 8601 times, both included), and `sort`
(`created`, the default, or `-created`). `GET /api/v1/users:issuers` lists the issuers with their counts.

```bash
curl -s "https://gw.example.com/api/v1/users?q=example.org&is_active=false&sort=-created" \
  -H "Authorization: Bearer $SERVICE_KEY"
```

## Admins and everyone else

Admins configure the gateway. Everyone else is a **user**: after signing in
they see the catalogue, the bundles with endpoints they can connect an MCP
client to, and nothing else. They authorise connectors, connect their own
accounts on per-user servers, and that is the extent of it; the management
API answers 403 to them outside the `/api/v1/me/…` routes
([status codes](/integrate/management-api#authentication)). The division of
responsibilities is spelled out on
[Authentication](/guide/authentication#administrators-and-users).

Admin status is re-evaluated at every login, from the email list and the admin claim (see
[Who is an admin](/self-hosting/identity-provider#who-is-an-admin)). To promote or demote someone, change
`BUNDLEMCP_ADMIN_EMAILS` or their group at the identity provider, and have them log in again.

## Deactivating a user

```bash
curl -s -X POST https://gw.example.com/api/v1/users/$USER_ID:deactivate \
  -H "Authorization: Bearer $SERVICE_KEY"
```

Deactivation is immediate: the user's admin sessions end, every OAuth token issued to their connectors and their
consents are revoked, and their upstream OAuth connections are deleted, so neither their own calls nor discovery of a
per-user upstream can use them any more.

It also sticks. When a deactivated user signs in at the identity provider again, through the admin UI or an MCP
client's OAuth flow, the gateway refuses them with a page saying their account is deactivated, creates no session and
issues no code. Only an administrator brings them back:

```bash
curl -s -X POST https://gw.example.com/api/v1/users/$USER_ID:activate \
  -H "Authorization: Bearer $SERVICE_KEY"
```

or **Reactivate** on the Users page. Nothing revoked at deactivation is restored: the user consents to their clients
and connects their upstream accounts again.

When someone leaves, deactivating them here is enough to keep them out of this gateway. Disable them at the identity
provider as well, so they lose access to everything else that trusts it.

## Deactivate or delete {#deactivate-or-delete}

Users are created when they first sign in, so the gateway cannot refuse someone it has forgotten. That is why there
are two actions, and they do opposite things:

| | Deactivate | Delete |
|---|---|---|
| Sessions, OAuth tokens, consents, upstream connections | Revoked | Revoked |
| The user record | Stays, marked deactivated | Removed |
| Their audit history | Stays, naming them | Stays, naming no one |
| Their next sign-in at the identity provider | Refused, until an admin reactivates them | Creates a new user with a new id |
| Use it to | Keep someone out | Make the gateway forget someone, such as throwaway test accounts |

```bash
curl -s -X DELETE https://gw.example.com/api/v1/users/$USER_ID \
  -H "Authorization: Bearer $SERVICE_KEY"
```

It answers `204`, and needs full access: a service key without scopes, or an admin. On the **Users** page, **Delete**
asks first and offers **Deactivate instead**. An admin cannot delete the user of their own session (`409`).

The deletion writes the audit record `user.deleted`, naming who deleted and, as `target_user_id`, the id of the user
removed; nothing else about them is kept. A person who comes back gets a new id, so an upstream server that keys its own
data by [`X-MCP-User`](/integrate/upstream-identity) sees a new user, unless `BUNDLEMCP_IDENTITY_SUBJECT` is `oidc`:
the identity provider's subject stays the same.

## Consents

When a user authorises an MCP client for an endpoint, the gateway shows a consent screen naming the client and the
endpoint, then remembers the decision per `(user, client, endpoint)`. Later authorisations for the same triple skip the
screen.

`GET /api/v1/users/{id}/consents` lists a user's consents. Revoking one with
`DELETE /api/v1/users/{id}/consents/{consent_id}` also revokes every token issued under it, so the client has to ask
again. The **Users** page exposes the same actions.

Users manage their own consents too, without an administrator: the catalogue page lists **Your connected clients**
with a **Withdraw** action, backed by `GET /api/v1/me/consents` and `DELETE /api/v1/me/consents/{consent_id}`. These
answer only a signed-in person (a service key gets `401`), never reveal another user's consents (an id that is not
theirs is `404`), and the delete is a cookie-authenticated mutation, so it must come from the gateway's own origin or
an allowed web app. Withdrawing revokes the tokens issued under the consent, exactly as an administrator's revocation
does.

Revoke a consent for a user when they report a connector they no longer use, or when a client's registration is
replaced.
