# Spec Delta

## MODIFIED Requirements

### Requirement: OPS-18 Management events in the audit log
The audit log SHALL also hold records of management actions that need a durable trace, distinguished by a `kind`:
`tool_call` for the records of OPS-1, `management` for these, and `tool_change` for the changes discovery finds in a
tool's definition ([UPS-44](../upstreams/spec.md)). A management record carries an `action` naming what happened, the
acting user or API key, the time and status `success`; it has no endpoint or bundle, and never a secret value. A record
of an action on a tool also names its server and tool; a record of an action on a user carries that user's id as
`target_user_id`, which outlives the user. A secret-bearing export ([SEC-11](../security/spec.md)) writes one with
action `export.secrets_included`, and deleting a user ([AUTH-41](../auth/spec.md)) writes `user.deleted`. A
`tool_change` record carries the server and tool names, the version, the classification as its `action` and the time;
it has no acting user or key, since the gateway itself found the change. `GET /api/v1/audit-records` filters by
`kind` and by `target_user_id`, and the CSV export carries `kind`, `action` and `target_user_id`.

#### Scenario: A secret-bearing export is recorded
- **WHEN** an admin exports with `include_secrets=true`
- **THEN** one audit record of kind `management` with action `export.secrets_included`, the admin's user id and the
  time exists, and it holds no secret value

#### Scenario: Tool-call records are unchanged
- **WHEN** a client calls a tool
- **THEN** its audit record has kind `tool_call` and no action, as before

#### Scenario: Filtering by kind
- **GIVEN** tool-call records and one management record
- **WHEN** `GET /api/v1/audit-records?kind=management` is called
- **THEN** only the management record is listed

#### Scenario: A changed tool is recorded
- **WHEN** discovery finds that tool `search` of server `docs` changed its description
- **THEN** one audit record of kind `tool_change` names `docs`, `search`, the new version and the action `text`, and
  has no user or key

#### Scenario: A deleted user stays findable in the log by id
- **GIVEN** an admin deleted a user
- **WHEN** `GET /api/v1/audit-records?target_user_id=<that id>` is called
- **THEN** the `user.deleted` record is listed, naming the admin as the actor
