# Spec Delta

## ADDED Requirements

### Requirement: UI-18 Deleting a user from the Users page
Each row of the *Users* page SHALL offer *Delete* ([AUTH-41](../auth/spec.md)) beside *Deactivate* or *Reactivate*,
except on the signed-in admin's own row. *Delete* SHALL ask for confirmation first. The confirmation SHALL name the
user and say that deleting removes their consents, connections and record, that a person who can still sign in at the
identity provider comes back as a new user, and that *Deactivate* is the way to keep someone out; it SHALL offer
*Deactivate* in its place. After a deletion the list SHALL keep its search, filters and page
([UI-17](../admin-ui/spec.md)), and the user SHALL no longer be listed.

#### Scenario: Deleting with confirmation
- **WHEN** an admin clicks *Delete* on a user's row and confirms
- **THEN** the user is no longer listed and the search, filters and page are unchanged

#### Scenario: The confirmation explains the difference
- **WHEN** an admin clicks *Delete* on a user's row
- **THEN** the confirmation names the user, says the person comes back as a new user if they sign in again, and offers
  *Deactivate* instead

#### Scenario: Cancelling changes nothing
- **WHEN** an admin clicks *Delete* and then cancels
- **THEN** the user is still listed and nothing was sent to the gateway

#### Scenario: No delete on one's own row
- **WHEN** an admin looks at their own row on the *Users* page
- **THEN** it offers no *Delete*
