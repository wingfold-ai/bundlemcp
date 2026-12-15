# Spec Delta

## ADDED Requirements

### Requirement: UI-16 Approval, deactivation and suspension in the admin UI
The *Settings* page SHALL offer the gateway-wide tool approval policy ([UPS-46](../upstreams/spec.md)) as a choice of
*Flag* and *Require approval*, each with a one-line explanation, and the switch `suspend_unhealthy_servers`
([UPS-49](../upstreams/spec.md)) with what it does. The upstream server's detail page SHALL offer the server's own
policy as *Inherit (currently <default>)* or one of the two modes. Every tool that is not served SHALL carry a badge
naming why ([UPS-47](../upstreams/spec.md)): *awaiting approval*, *deactivated*, *server suspended* or *stale*, in the
server's tool list and in the bundle's tool curation table. For a tool awaiting approval, the change dialog
([UI-15](../admin-ui/spec.md)) SHALL say that clients do not see the tool and its action SHALL read *Approve*; a tool
marked changed with kind `added` shows its whole definition there. Each tool on the server's detail page SHALL offer
*Deactivate* or *Activate* ([UPS-48](../upstreams/spec.md)). The upstream server list and the server's detail page
SHALL mark a suspended server.

#### Scenario: An admin requires approval for one server
- **GIVEN** the default policy `flag`
- **WHEN** the admin chooses *Require approval* for server `notes` on its detail page and saves
- **THEN** the detail page shows *Require approval* as the server's policy, and the *Settings* page still shows *Flag*
  as the default

#### Scenario: A tool awaiting approval is shown and approved
- **GIVEN** server `notes` with policy `require_approval` and its tool `search` whose description changed
- **WHEN** the admin opens the detail page of `notes` and the badge of `search`
- **THEN** the badge reads *awaiting approval*, the dialog shows the description diff and offers *Approve*
- **AND** after *Approve* the badge is gone

#### Scenario: An admin deactivates a tool
- **WHEN** the admin clicks *Deactivate* on tool `search` of server `notes`
- **THEN** `search` carries a *deactivated* badge on the detail page and in the curation table of every bundle with
  `notes`, and *Activate* is offered in place of *Deactivate*
