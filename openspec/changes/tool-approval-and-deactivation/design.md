# Design

## Context

detect-tool-definition-changes (archived 2026-12-15) keeps every tool definition as a version and marks a tool changed
until an admin acknowledges it (`version`, `acknowledged_version`, `changed_since`, `pending_changes` on the tool);
serving is untouched by it. Every listed and every called tool passes one presentation chain (`ToolChain`: stale filter,
curation, profile, overrides), so a stage added there governs `tools/list` and `tools/call` alike. Runtime settings are
a frozen `RuntimeSettings` model whose fields form the config registry, which accepts only booleans and numbers today. A
config or server write publishes an invalidation event, and a bundle invalidation tells that bundle's live clients to
list again. A server records `last_discovered_at`, set by the first successful discovery.

## Goals / Non-Goals

**Goals:**

- Admins choose, gateway-wide and per server, whether an unreviewed tool is served (flagged) or waits for approval.
- An admin can take a tool out of service without losing its curation, and put it back.
- A server that keeps failing can be kept away from clients until it answers again.
- One answer to "why is this tool not served", the same in serving, in the API and in the admin app.
- Every change to what is served reaches every client on every replica at once.

**Non-Goals:**

- Serving a previously approved definition while a change waits ("hold"): calls would still run the upstream's new
  code, so it hides the new description without making the tool safe.
- A policy per kind of change or per bundle; approval for prompts and resources.
- Validating each call's arguments against the upstream's current schema.
- Deactivating a whole server by hand (disabling its membership in each bundle does that), and deactivation for a
  period or until a time.

## Decisions

**One serving rule, `ToolServing.of(server, tool, settings)`** (domain, `domain/servers/`), answering `served`,
`awaiting_approval`, `deactivated`, `server_suspended` or `stale`, in that precedence for the reasons not to serve.
The serving chain, the tool reads and the curation read all call it, so the API never says a tool is served when
clients do not see it. *Alternative:* a separate filter per reason. Rejected: four filters would each need the others'
order, and the reads would have to repeat it.

**The policy is evaluated while serving.** A presentation stage, `ServingGate` (domain, `domain/bundles/`), replaces
`StaleToolFilter` at the head of the chain and drops every tool whose `ToolServing` is not `served`. *Alternative:*
decide at discovery and store a "withheld" flag. Rejected: a policy change would then need a rewrite of every changed
tool and would not reach tools already waiting until their next discovery.

**`ToolApprovalPolicy`** (domain, `domain/servers/`) is a StrEnum `flag | require_approval` with
`effective(server_value, default)`; `McpServer.tool_approval_policy: ToolApprovalPolicy | None`, where `None` names
the inherit state.

**`added` is a change kind like the others.** `ToolChangeKind.ADDED`; `sync_tools` records a first-seen tool as
version 1 with changes `[added]` and calls `note_change`, unless the server has no `last_discovered_at` yet (its first
successful discovery), in which case the tool starts acknowledged as today. The audit record and the
`discovery.tool_changed` log follow from the existing path. The diff dialog shows an added tool against an empty
definition. *Alternative:* a separate "new" marker. Rejected: it would duplicate the marker, the route and the badge.

**Tool deactivation is a timestamp, not configuration.** `Tool.deactivated_at` (`None` when active), set and cleared
by two action routes on `ServerController`, each calling one method of a `ToolAvailabilityService` (application,
`application/management/`), which writes the management audit record and invalidates the server's bundles. Discovery
never writes the field, and it is not in the configuration document, so a bootstrap or an import never reactivate a
tool. Approval and deactivation are independent: approving clears the change marker and leaves `deactivated_at` alone.

**Suspension is derived from health, not stored.** A server is suspended when `suspend_unhealthy_servers` is on and
its `health_status` is `error`; `ToolServing` reads both, so turning the setting off serves every server again at
once, and nothing has to be cleared when a server recovers. Discovery keeps probing a suspended server (the sweep and a
manual refresh), and live calls stop reaching it because its tools are not served, so recovery comes from a probe.
`UpstreamHealth`, where a failure or success is counted, invalidates the server's bundles when `health_status` moves
between `ok` and `error` and the setting is on. A suspended server's prompts and resources are left out by the bundle
code that leaves out a disabled member's. *Alternative:* a stored `suspended_at`. Rejected: it would duplicate
`health_status` and need clearing on every recovery path. *Alternative:* suspend on by default. Rejected: on upgrade it
would hide every server already in error, which is a change of behaviour admins did not choose.

**The runtime registry learns choice-valued keys.**
`RuntimeSettings.tool_approval_policy: ToolApprovalPolicy = Field(default=FLAG)` and
`suspend_unhealthy_servers: bool = Field(default=False)`; `ConfigSetting.value_type` widens to a `StrEnum`, whose
`coerce` accepts exactly its values. The chain receives the default from the runtime config snapshot (no I/O). A
`config:tool_approval_policy` or `config:suspend_unhealthy_servers` invalidation reloads the setting and invalidates
every bundle.

**Notifications.** Approving a tool that was `awaiting_approval`, changing a server's policy, every deactivation or
activation, and a suspended server's health moving to or from `error` invalidate the server's bundles; changing either
setting invalidates every bundle.

**Migration 0020** adds `mcp_servers.tool_approval_policy` (nullable string) and `tools.deactivated_at` (nullable
timestamp). Nothing to backfill: every server inherits `flag`, every tool is active, and suspension is off.

**Layers:** domain (`ToolApprovalPolicy`, `ToolServing`, `ServingGate`, `ADDED`, the new fields); application (the
availability service, `serving` and `suspended` on the reads, the invalidations); infrastructure (row columns,
migration); api (two action routes); web (selects, the switch, badges, actions).

## Risks / Trade-offs

- **Require approval breaks clients mid-session.** A client that listed tools before a change and calls the tool after
  it is refused as an unknown tool. That is the intent; the list-changed notification lets well-behaved clients
  notice first.
- **`added` on upgrade.** Tools of servers discovered before the upgrade are not marked; only tools first listed after
  it are. A server with no successful discovery yet (never reachable) starts approved on its first one.
- **Recovery waits for a probe.** A suspended server gets no live calls, so it is served again only after the next
  successful probe: the periodic refresh (30 minutes by default) or a manual refresh. A shorter probe interval for
  servers in error is a possible follow-up.
- **A flapping server makes clients re-list.** Each move between `ok` and `error` notifies; `server_error_attempts`
  already damps the move to `error`.
- **A policy change invalidates every bundle** (for the default) or every bundle of the server: one re-list per
  connected client, as a config change already causes.

## Migration Plan

1. Deploy: migration 0020 runs; every server inherits `flag` and is active, so serving is unchanged.
2. An admin chooses a default or per-server policies, turns suspension on if wanted, and deactivates tools.
3. Rollback: downgrade 0020 drops the policy and the deactivation state, and the setting keys are ignored; every tool is
   served as under `flag`.

## Open Questions

- None blocking.
