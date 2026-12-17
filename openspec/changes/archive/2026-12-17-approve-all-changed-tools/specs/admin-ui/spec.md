# Spec Delta

## ADDED Requirements

### Requirement: UI-19 Approving all changed tools of a server
While a server has tools marked changed, the *Tools* card on its detail page SHALL offer *Approve all* with the number
of changed tools. It SHALL open a confirmation listing every tool it will approve with the kinds of change found
([UPS-44](../upstreams/spec.md)), a breaking change marked as such, and SHALL approve exactly the tools and versions it
listed ([UPS-50](../upstreams/spec.md)). Cancelling SHALL approve nothing. When the approval is refused because a tool
changed again, the dialog SHALL say so and show the tools as they are now. No page SHALL offer to approve the changed
tools of several servers at once.

#### Scenario: An admin approves all changed tools of a server
- **GIVEN** server `notes` with changed tools `search` and `export`, `export` with a breaking change
- **WHEN** the admin clicks *Approve all (2)* on the detail page of `notes`
- **THEN** the confirmation lists `search` and `export`, marks `export` as breaking, and after confirming neither tool
  carries a *changed* badge and *Approve all* is gone

#### Scenario: Cancelling approves nothing
- **WHEN** the admin opens *Approve all* and cancels
- **THEN** every tool still carries its *changed* badge

#### Scenario: No changed tools, no action
- **GIVEN** server `notes` without changed tools
- **THEN** its *Tools* card offers no *Approve all*
