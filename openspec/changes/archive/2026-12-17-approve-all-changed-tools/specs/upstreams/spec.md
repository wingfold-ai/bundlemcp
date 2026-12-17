# Spec Delta

## ADDED Requirements

### Requirement: UPS-50 Approving every changed tool of one server
An admin or a key with `upstreams:write` access SHALL be able to approve several changed tools of one server in one
request (`POST /api/v1/upstreams/{name}/tools:acknowledge`), naming each tool together with the version of its
definition the caller reviewed. Every named tool SHALL then be approved as by a single approval
([UPS-47](../upstreams/spec.md)): its marker is cleared, it is served if it was awaiting approval, and one
`tool.acknowledged` audit record is written for it, naming the actor, the server and the tool. The request SHALL be all
or nothing: if a named tool does not exist on the server, or its current version is not the one named, nothing is
approved and the caller is told which tool and why. A named tool that is no longer marked changed at the named version
is accepted and left as it is, without an audit record. Tools of the server that the request does not name SHALL stay
as they are. There SHALL be no request that approves the tools of more than one server: the list of changed tools
across servers ([UPS-45](../upstreams/spec.md)) stays read-only.

#### Scenario: Approving a server's changed tools at once
- **GIVEN** server `notes` with changed tools `search` at version 2 and `export` at version 3
- **WHEN** an admin approves `search` version 2 and `export` version 3 of `notes` in one request
- **THEN** neither is marked changed, and two `tool.acknowledged` records name the admin, `notes` and each tool

#### Scenario: A tool that changed again refuses the whole request
- **GIVEN** server `notes` with changed tools `search` at version 2 and `export` at version 3
- **WHEN** an admin approves `search` version 2 and `export` version 2
- **THEN** the request is refused naming `export` and its current version, and both tools are still marked changed

#### Scenario: An unknown tool refuses the whole request
- **WHEN** an admin approves `search` version 2 and `missing` version 1 of `notes`
- **THEN** the request is refused as not found naming `missing`, and `search` is still marked changed

#### Scenario: Unnamed tools stay changed
- **GIVEN** server `notes` with changed tools `search` and `export`
- **WHEN** an admin approves only `search`
- **THEN** `export` is still marked changed

#### Scenario: Approved tools waiting for approval are served
- **GIVEN** server `notes` with policy `require_approval` and two tools awaiting approval
- **WHEN** an admin approves both in one request
- **THEN** both are listed on every endpoint of a bundle with `notes`, and its clients are told to list tools again

#### Scenario: A read-only key cannot approve
- **WHEN** a service key without `upstreams:write` approves tools of `notes`
- **THEN** the request is refused as forbidden and nothing is approved
