# Spec Delta

## ADDED Requirements

### Requirement: UI-17 Users page is searchable, filterable and paginated
The *Users* page SHALL offer a search box and filters for login source, role, status, whether the user connected a
client, and sign-up dates, plus a choice of oldest or newest first, all applied by the management API
([MGMT-24](../management/spec.md)). The login-source filter SHALL offer the issuers the API lists, each with its number
of users. Each row SHALL show the user's login source and sign-up date. The page SHALL page through the matching users,
loading only the page shown; it SHALL say which users of how many match and offer the first, previous, next and last
page, disabling a control that would leave the list. *Clear filters* SHALL restore the unfiltered list. Search,
filters, sort and page SHALL be part of the page's URL, so a reload or a shared link opens the same view; changing the
search, a filter or the sort SHALL return to the first page, and a page beyond the last SHALL show the last page.
*Consents*, *Deactivate* and *Activate* ([AUTH-11](../auth/spec.md), [AUTH-20](../auth/spec.md)) SHALL work for a
user on any page and leave the view as it was.

#### Scenario: Finding a user by email
- **GIVEN** a gateway with 900 users, one of them `joel@example.com`
- **WHEN** the admin types `joel` into the search box
- **THEN** the list shows the matching users, including `joel@example.com`, and the count of matches

#### Scenario: Newest signups
- **WHEN** the admin chooses newest first
- **THEN** the first row is the most recently provisioned user and the list is on its first page

#### Scenario: Narrowing to one login source
- **GIVEN** users from two identity providers
- **WHEN** the admin picks one provider in the login-source filter
- **THEN** only that provider's users are listed, and the filter showed how many users each provider has

#### Scenario: Paging through matches
- **GIVEN** 120 users match and a page holds 50
- **WHEN** the admin goes to the last page
- **THEN** it shows users 101 to 120 of 120 and *Next* is disabled

#### Scenario: The view survives a reload
- **GIVEN** the admin searched, filtered to inactive users and went to the second page
- **WHEN** they reload the browser
- **THEN** the same search, filter and page are shown

#### Scenario: An action keeps the view
- **GIVEN** the admin is on the third page of a filtered list
- **WHEN** they deactivate a user shown there
- **THEN** the user shows as inactive, and the filter and page are unchanged

#### Scenario: Clearing filters
- **GIVEN** a search and two filters are set
- **WHEN** the admin clicks *Clear filters*
- **THEN** the unfiltered list is shown from its first page
