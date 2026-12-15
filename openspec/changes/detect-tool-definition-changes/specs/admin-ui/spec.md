# Spec Delta

## ADDED Requirements

### Requirement: UI-15 Changed tools
The admin UI SHALL show a *changed* badge on every tool marked changed ([UPS-45](../upstreams/spec.md)), in the
discovered tools of the upstream server's detail page and in the bundle's tool curation table, with the classifications
([UPS-44](../upstreams/spec.md)) and the time of the first unacknowledged change. Opening the badge SHALL show the
differences between the last acknowledged version and the newest one: the title and description as a text diff, the
input schema, output schema and annotations as a structural diff. An *Acknowledge* action there, offered only to callers
allowed to acknowledge, clears the badge. The upstream server list SHALL show how many of a server's tools are changed.

#### Scenario: A changed description is shown as a diff
- **GIVEN** tool `search` whose description changed since it was acknowledged
- **WHEN** the admin opens the upstream's detail page and the *changed* badge of `search`
- **THEN** the dialog shows the removed and the added description text, and the classification `text`

#### Scenario: Acknowledging clears the badge
- **WHEN** the admin clicks *Acknowledge* in that dialog
- **THEN** `search` no longer carries the *changed* badge on the detail page or in the curation table of any bundle
