# Spec Delta

## ADDED Requirements

### Requirement: UPS-46 Tool approval policy
A **tool approval policy** SHALL decide what clients are served while a tool is marked changed
([UPS-45](../upstreams/spec.md)). It has two modes: `flag` (the tool is served with its newest definition and only
marked) and `require_approval` (the tool is not served until an admin approves it, [UPS-47](../upstreams/spec.md)). The
gateway-wide default SHALL be the runtime setting `tool_approval_policy`, default `flag`, read and set through
`GET /api/v1/config` and `PUT /api/v1/config/tool_approval_policy`; any other value is rejected with 422. Each server
SHALL carry a field `tool_approval_policy`, one of the two modes or `null` to inherit the default; the field is part of
the server's management API representation and of the configuration document ([MGMT-9](../management/spec.md)), and
setting it does not probe the server. A server's policy is its own value when set, else the default, and it applies to
every kind of change alike. The policy SHALL be evaluated whenever a tool is listed or called, not when the change was
found, so changing the default or a server's value applies at once to tools already marked changed; when that alters
what any client is served, the clients of every bundle containing an affected server are told to list tools again
([BND-7](../bundles/spec.md)).

#### Scenario: The default is flag
- **GIVEN** no stored `tool_approval_policy` and a server whose field is `null`
- **WHEN** a tool of that server changes its description
- **THEN** clients are served the new description at once and the tool is marked changed

#### Scenario: A server overrides the default
- **GIVEN** the default `flag` and server `notes` with `tool_approval_policy` `require_approval`
- **WHEN** a tool of `notes` changes its description
- **THEN** the tool is no longer listed on any endpoint until it is approved
- **AND** a changed tool of another server is still served with its new definition

#### Scenario: Changing the policy applies to tools already changed
- **GIVEN** server `notes` inherits `flag` and its tool `search` is marked changed and served
- **WHEN** an admin sets the default to `require_approval`
- **THEN** `search` is no longer listed, and connected clients of the bundles containing `notes` are told to list tools
  again

#### Scenario: An unknown mode is refused
- **WHEN** an admin sets `tool_approval_policy` to `hold`, as the default or on a server
- **THEN** the response is 422 and the stored policy is unchanged

### Requirement: UPS-47 Tools awaiting approval
A tool that discovery finds for the first time SHALL be recorded as a change of kind `added`
([UPS-44](../upstreams/spec.md)), with an audit record like any other change, and marked changed
([UPS-45](../upstreams/spec.md)), except for the tools of a server's first successful discovery, which start approved.
Under `require_approval` ([UPS-46](../upstreams/spec.md)) a tool marked changed SHALL NOT be served: it is not listed,
and calling it is refused as an unknown tool. Approving a tool is acknowledging it (`POST
/api/v1/upstreams/{name}/tools/{tool}:acknowledge`): from then on its newest definition is served, and when that
alters what clients are served, the clients of every bundle containing the server are told to list tools again. Under
`flag` a tool marked changed, an added one included, is served as before. Tool reads, and the bundle's tool curation
listing, SHALL report whether each tool is served and, if not, why: `served`, `awaiting_approval`, `deactivated`
([UPS-48](../upstreams/spec.md)), `server_suspended` ([UPS-49](../upstreams/spec.md)) or `stale`
([UPS-19](../upstreams/spec.md)). When several apply, the first of `server_suspended`, `deactivated`, `stale`,
`awaiting_approval` is reported.

#### Scenario: A changed tool waits for approval
- **GIVEN** server `notes` with policy `require_approval` and its approved tool `search`
- **WHEN** the upstream changes the description of `search` and discovery runs
- **THEN** `search` is not listed on any endpoint, a call to it is refused as an unknown tool, and the tool read
  reports it as `awaiting_approval`

#### Scenario: Approving serves the tool again
- **GIVEN** that tool awaiting approval
- **WHEN** an admin acknowledges `search`
- **THEN** `tools/list` shows the new description, and connected clients are told to list tools again

#### Scenario: A new tool waits for approval
- **GIVEN** server `notes`, discovered before, with policy `require_approval`
- **WHEN** the upstream starts listing a tool `export` and discovery runs
- **THEN** `export` is recorded as a change of kind `added` and is not served until it is approved

#### Scenario: A new tool is flagged under flag
- **GIVEN** server `notes`, discovered before, with policy `flag`
- **WHEN** the upstream starts listing a tool `export`
- **THEN** `export` is served at once and marked changed with kind `added`

#### Scenario: A new server's tools start approved
- **GIVEN** the default policy `require_approval`
- **WHEN** an admin registers server `docs` and its first discovery finds three tools
- **THEN** all three are served and none is marked changed

### Requirement: UPS-48 Tool deactivation
An admin SHALL be able to deactivate and activate a single tool with `POST
/api/v1/upstreams/{name}/tools/{tool}:deactivate` and `:activate` (access `upstreams:write`), independently of any
change to it; each answers the updated tool and writes a `management` audit record (`tool.deactivated`,
`tool.activated`) naming the server, the tool and the acting user or key. A deactivated tool SHALL NOT be served in any
bundle: it is not listed and calling it is refused as an unknown tool. Deactivation keeps the bundles' curation, the
overrides and the tool history, discovery keeps recording changes to the tool, and approving a change does not
activate it. Deactivating or activating a tool tells the clients of every bundle containing the server to list tools
again. Deactivation is operational state, not configuration: it is not part of the configuration document
([MGMT-21](../management/spec.md)), and an import or bootstrap leaves it as it is. Tool reads SHALL carry the time of
the deactivation, or `null` when active.

#### Scenario: A deactivated tool is not served anywhere
- **GIVEN** tool `search` of server `notes`, enabled in two bundles
- **WHEN** an admin deactivates `search`
- **THEN** neither bundle's endpoints list it, a call to it is refused as an unknown tool, and its curation in both
  bundles is unchanged
- **AND** after `:activate` both bundles serve it again with that curation

#### Scenario: Approval does not activate a deactivated tool
- **GIVEN** tool `search` is deactivated and marked changed
- **WHEN** an admin approves the change
- **THEN** `search` is no longer marked changed and is still not served

#### Scenario: Deactivation is audited
- **WHEN** an admin deactivates tool `search` of server `notes`
- **THEN** a `management` audit record with action `tool.deactivated` names `notes`, `search` and the admin

### Requirement: UPS-49 Unhealthy servers are suspended
When the runtime setting `suspend_unhealthy_servers` is `true` (default `false`), a server whose `health_status` is
`error` ([UPS-4](../upstreams/spec.md)) SHALL NOT be served in any bundle: none of its tools are listed and calling one
is refused as an unknown tool, and its prompts and resources are left out of the bundles' listings. Discovery keeps
probing it, on the periodic refresh ([UPS-23](../upstreams/spec.md)) and on a manual refresh, and the first successful
probe, which sets `health_status` back to `ok`, serves it again. Both transitions, and changing the setting while a
server is in error, tell the clients of every bundle containing the server to list again. The server's management
representation and the admin UI show that it is suspended.

#### Scenario: A failing server is taken out of service
- **GIVEN** `suspend_unhealthy_servers` is `true` and server `notes` is a member of bundle `work`
- **WHEN** `notes` reaches `health_status` `error`
- **THEN** none of its tools are listed on the endpoints of `work`, and connected clients are told to list again

#### Scenario: A recovered server is served again
- **GIVEN** that suspended server
- **WHEN** a refresh probes `notes` successfully
- **THEN** its tools are listed again on the endpoints of `work`, and connected clients are told to list again

#### Scenario: Off by default
- **GIVEN** no stored `suspend_unhealthy_servers`
- **WHEN** server `notes` reaches `health_status` `error`
- **THEN** its tools are still listed, as before this requirement

## MODIFIED Requirements

### Requirement: UPS-44 Change classification
Every version after the first SHALL be classified against the one before it, with one or more of:

- `text`: the title, the description or the annotations differ;
- `schema_additive`: the input schema differs only by new properties that are not required, and the output schema
  differs only by new properties or is declared where there was none;
- `schema_breaking`: either schema differs in any other way, for example an input property removed, its type changed
  or newly required, a result property removed or retyped, or the output schema no longer declared.

A schema change that the gateway cannot show to be additive SHALL be classified `schema_breaking`. A tool that goes
stale is recorded as a change classified `removed`, and one that is listed again as `reappeared`; neither adds a
definition version unless its definition also changed. A tool listed for the first time after the server's first
successful discovery is recorded as a change classified `added`, with its first definition as version 1; the tools
found by that first discovery are not. Each classified change SHALL write an audit record of kind
`tool_change` ([OPS-18](../operations/spec.md)) naming the server, the tool, the version and the classification, and
log a `discovery.tool_changed` warning with the same fields.

#### Scenario: A description change is a text change
- **WHEN** only a tool's description changes
- **THEN** the new version is classified `text`, and one `tool_change` audit record names the tool and `text`

#### Scenario: A new optional parameter is additive
- **WHEN** a tool's input schema gains a property `limit` that is not in `required`
- **THEN** the new version is classified `schema_additive`

#### Scenario: A newly required parameter is breaking
- **WHEN** a tool's input schema adds `limit` to `required`
- **THEN** the new version is classified `schema_breaking`

#### Scenario: A removed result property is breaking
- **WHEN** a tool's output schema no longer lists the property `total`
- **THEN** the new version is classified `schema_breaking`

#### Scenario: A new result property is additive
- **WHEN** a tool's output schema gains the property `next_cursor`
- **THEN** the new version is classified `schema_additive`

#### Scenario: Description and schema change together
- **WHEN** a tool's description changes and a property's type changes in the same discovery
- **THEN** the new version is classified both `text` and `schema_breaking`

#### Scenario: A vanished tool is recorded as removed
- **WHEN** a discovery no longer lists tool `beta`
- **THEN** a `tool_change` audit record names `beta` and `removed`, and `beta` has no new version

#### Scenario: A tool new to a discovered server is added
- **GIVEN** server `crm` has been discovered before
- **WHEN** a discovery lists a tool `export` for the first time
- **THEN** `export` has version 1, a `tool_change` audit record names `export` and `added`, and `export` is marked
  changed

#### Scenario: The first discovery adds nothing
- **WHEN** a newly registered server is discovered for the first time and lists `search` and `export`
- **THEN** neither tool is classified `added` nor marked changed

### Requirement: UPS-45 Changed tools wait for acknowledgement
A tool SHALL be marked **changed** from the first classified change after the version an admin last acknowledged
until an admin acknowledges it again, with `POST /api/v1/upstreams/{name}/tools/{tool}:acknowledge` (access
`upstreams:write`). Tool reads SHALL carry the marker, the time of the oldest unacknowledged change and the union of
the unacknowledged classifications, and `GET /api/v1/changed-tools` (access `read`) SHALL list every changed tool
of every server, oldest change first. Acknowledging records the current version as reviewed and writes a `management`
audit record with action `tool.acknowledged` naming the acting user or key. Under the `flag` approval
policy (UPS-46), being changed SHALL NOT alter what clients are served: a
changed tool is listed and called with its newest definition. Under `require_approval` a changed tool is not served
until it is acknowledged (UPS-47).
Tools cached before the history existed start acknowledged.

#### Scenario: A changed tool stays marked until acknowledged
- **GIVEN** tool `search` changed twice since it was last acknowledged, once `text` and once `schema_additive`
- **WHEN** an admin reads the server's tools
- **THEN** `search` is marked changed with both classifications and the time of the first change
- **AND** `GET /api/v1/changed-tools` lists `search`
- **AND** after `POST .../tools/search:acknowledge` it is no longer marked changed and no longer listed there

#### Scenario: Serving is unchanged
- **GIVEN** tool `search` is marked changed and its server's effective approval policy is `flag`
- **WHEN** a client calls `tools/list` on an endpoint of a bundle containing the server
- **THEN** `search` is listed with its newest description
