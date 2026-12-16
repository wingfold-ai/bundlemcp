# Spec Delta

## ADDED Requirements

### Requirement: MGMT-24 Searching and filtering users
`GET /api/v1/users` SHALL accept these optional query parameters, every one given narrowing the result further:
`q`, which matches a user whose email or display name contains it ignoring case, or whose id or OIDC subject equals
it; `issuer`, the identity provider issuer the user came from; `is_admin` and `is_active`; `has_consents`, whether
the user holds at least one active OAuth consent ([AUTH-11](../auth/spec.md)); `created_from` and `created_to`, the
sign-up time range, both ends included; and `sort`, `created` (creation time then id, the default of
[MGMT-5](spec.md)) or `-created` (the reverse). Paging ([MGMT-5](spec.md)) applies to the matching users and `total`
SHALL count them. Each user in the list SHALL carry its issuer, OIDC subject and sign-up time. `GET
/api/v1/users:issuers` SHALL list every issuer that has users, with its number of users. A `q` that is blank after
trimming SHALL be ignored, an unknown `sort` or a malformed time or boolean SHALL be rejected with 422, and both routes
SHALL require full access, like the rest of user administration.

#### Scenario: Searching by part of an email
- **GIVEN** users `Ana@Example.org`, `ben@example.org` and `carla@other.net`
- **WHEN** an admin lists `/api/v1/users?q=EXAMPLE`
- **THEN** the result holds Ana and Ben, and `total` is 2

#### Scenario: Searching by subject
- **GIVEN** a user whose OIDC subject is `5f0c…`
- **WHEN** an admin lists `/api/v1/users?q=5f0c…` with the whole subject
- **THEN** the result holds that user only

#### Scenario: Filters combine
- **GIVEN** active and inactive users from two issuers
- **WHEN** an admin lists `/api/v1/users?issuer=<first issuer>&is_active=false`
- **THEN** the result holds only the inactive users of the first issuer

#### Scenario: Newest first
- **WHEN** an admin lists `/api/v1/users?sort=-created&limit=1`
- **THEN** the one user returned is the most recently provisioned one

#### Scenario: Users who connected a client
- **GIVEN** one user with an active consent and one whose only consent was revoked
- **WHEN** an admin lists `/api/v1/users?has_consents=true`
- **THEN** only the first user is returned

#### Scenario: Login sources
- **GIVEN** three users from one issuer and one from another
- **WHEN** an admin calls `/api/v1/users:issuers`
- **THEN** it lists both issuers with 3 and 1 users

#### Scenario: Unknown sort
- **WHEN** an admin lists `/api/v1/users?sort=email`
- **THEN** the response is 422
