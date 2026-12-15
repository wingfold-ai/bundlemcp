# Proposal

## Why

An upstream can change a tool's description, annotations or input schema at any time, and bundlemcp passes the change to
every client within one discovery: today the cached definition is overwritten in place
([UPS-18](../../specs/upstreams/spec.md)) and nothing records what it was before. A description is the prompt of the
model deciding whether to call the tool, so a changed one is the MCP "rug pull" (Invariant Labs, 2025; OWASP MCP
Security Cheat Sheet), and an admin has no way to notice it. This is the first of the three changes of the v0.5
*Tool integrity* roadmap theme: detect and warn, without yet changing what clients are served.

## What Changes

- Discovery also captures each tool's **output schema** (the JSON Schema of its structured result), which it drops
  today. It is cached verbatim, part of the definition hash, served in `tools/list` like the input schema, and kept in
  the history. Today a client never sees a tool's output schema through bundlemcp, and a change to it goes unnoticed.
- Discovery keeps a **version history** of each tool's definition instead of only overwriting it: every new hash becomes
  a new version (title, description, input and output schema, annotations, hash, when it was first seen). The cached
  tool stays the current version, so serving is unchanged.
- Each change is **classified**: `text` (title, description or annotations changed: the change that can carry injected
  instructions), `schema_additive` (only new optional input properties, or only new result properties or a newly
  declared output schema), `schema_breaking` (any other change to either schema), `removed` (the tool went stale) and
  `reappeared`. A schema change that cannot be shown to be additive is breaking.
- A changed tool carries a **changed** marker until an admin **acknowledges** it. The management API exposes the
  marker on tool reads, the history at `GET /api/v1/upstreams/{name}/tools/{tool}/versions`, and
  `POST /api/v1/upstreams/{name}/tools/{tool}:acknowledge`.
- Every change writes an **audit record** of a new kind `tool_change` (server, tool, classification; no acting user)
  and a `discovery.tool_changed` warning, which reaches the live log ([OPS-14](../../specs/operations/spec.md)).
- The admin UI shows a *changed* badge on the server's tool list and in the bundle curation table, a diff of the
  latest version against the one before, and an *Acknowledge* action.
- Serving stays auto-accept: clients see the new definition exactly as today. Holding a change back is the next change
  (*review before serving*).

Not in this change: the **webhook** the milestone task suggests. The management spec lists webhooks and event
subscriptions as out of scope ("poll `audit-records`"); the audit kind added here is what a poller filters on. Adding a
webhook needs that decision reopened first.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `upstreams`: adds UPS-43 (tool definition history), UPS-44 (change classification) and UPS-45 (changed marker and
  acknowledgement); modifies UPS-18 (the hash covers the output schema, and a changed hash also records a version)
  and UPS-21 (output schemas stored verbatim and served); corrects UPS-23, which still said upstream connections are
  per call and never receive `list_changed` between calls.
- `operations`: modifies OPS-18 (a third audit kind, `tool_change`, written by discovery).
- `admin-ui`: adds UI-15 (changed badge, diff and acknowledge on the server detail and bundle curation pages).

## Impact

- **Gateway:** `domain/servers/tool_sync.py` returns what changed per tool, a new classifier beside it, a
  `ToolVersion` entity and repository, the discovery service writes versions and audit records in the same unit of
  work; tool read schema, server controller (two routes), audit kind enum.
- **Gateway, output schema:** `ProbedTool`, `Tool`, `ToolRow`, the probe, the hash, `ListedTool` and the `tools/list`
  entry gain `output_schema`.
- **Storage:** migration `0019`, a nullable `tools.output_schema`, a table `tool_versions` (tool id, version number,
  definition, hash, classification,
  first seen) with one backfilled version per existing tool; on `tools`, `acknowledged_version`,
  `changed_since` and `pending_changes`.
  Expand-only.
- **API:** new routes and fields above; `AuditKind.TOOL_CHANGE`; the web app's generated types follow.
- **Web:** `UpstreamToolsCard.vue`, `BundleToolCuration.vue`, a diff dialog.
- **Decision:** ADR-0070, tool definition history and change classification.
- **Docs:** the tool-curation and upstream pages, the audit page, the roadmap (v0.5 first theme in progress).
- **Compatibility:** tool calls are unchanged. `tools/list` now carries `outputSchema` for tools whose upstream
  declares one, as the MCP specification defines it; the first discovery after the upgrade records the output schemas
  it finds without reporting them as changes.
- **Resolves:** no GitHub issue; second-brain task "bundlemcp Tool integrity 1: detect and warn on tool definition
  changes" of the milestone *bundlemcp v0.5 Tool integrity*.
