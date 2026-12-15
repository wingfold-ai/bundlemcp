# Design

## Context

Discovery reconciles a probe with the cache in `sync_tools` (domain, `domain/servers/tool_sync.py`): it hashes title,
description, input schema and annotations (`tool_schema_hash`) and, when the hash moved, overwrites the `ToolRow` in
place. The discovery service (application, `application/discovery/discovery_service.py`) writes the staged rows and
announces `list_changed` in one unit of work. Nothing keeps the old definition, and the staged list does not say why a
tool was staged. The audit log already has a `kind` (`tool_call`, `management`, OPS-18) and nullable `server_name` and
`tool_name` columns. The probe drops each tool's `outputSchema`, so the gateway neither caches nor serves it, and a
change to it is invisible; tool results, including `structuredContent`, already pass through unchanged.

## Goals / Non-Goals

**Goals:**
- Record every definition a tool has had, with why it changed, in the write that already changes the cache.
- Give the next change (*review before serving*) what it needs: a last-acknowledged version to serve and a diff to
  review.

**Non-Goals:**
- Changing what clients are served (next change).
- A webhook or event push: out of scope in the management spec; pollers filter `audit-records?kind=tool_change`.

- History for prompts and resources ([UPS-24](../../specs/upstreams/spec.md)); they can follow the same pattern later.

## Decisions

**A separate `tool_versions` table, the `tools` row stays the current version.** Serving, curation and every join keep
reading `tools` unchanged; the history is written beside it. *Alternative:* make `tools` append-only with a current
flag. Rejected: every read path and the `(server_id, name)` uniqueness would change for a feature no read path needs.

**`sync_tools` reports the reason per staged tool.** `ToolSync.staged` becomes a list of `StagedTool` (domain): the
tool plus `previous` (the definition before, or none for a new tool) and `transition` (`new`, `redefined`, `stale`,
`reappeared`). The discovery service turns `redefined` into a version plus a classification, `stale` into `removed`,
`reappeared` into `reappeared`. The domain stays free of I/O and the classification is testable on plain objects.

**Output schemas join the definition.** The probe keeps `outputSchema`, the cache stores it verbatim beside the
input schema, the hash covers it, and `tools/list` serves it. Serving it is what the MCP specification expects of a
tool that declares one, and the result it describes already reaches the client untouched. A client on a revision
before output schemas ignores the field, as it already ignores `title`. *Alternative:* cache and hash it for change
detection but keep it out of `tools/list`. Rejected: it would detect changes to something no client sees, while
clients that validate structured results would keep missing the schema.

**No false alarm on upgrade.** The hash covers the output schema only when a tool declares one, so a tool
without one keeps its hash. Adding the output schema to the hash moves the hash of every tool that declares one.
The migration marks existing tools `output_schema_captured = false`; the first discovery that finds such a tool
takes its output schema as a new, unclassified version (or, when it declares none, only sets the flag), with no
changed marker and no audit record. Clients are told through `list_changed`, since they now see the schema.
A second, real change is reported as usual. *Alternative:* recompute hashes in the migration. Rejected: the
migration cannot reach the upstreams, so it does not know the output schemas.

**Classification is a pure function in the domain** (`domain/servers/tool_change_classifier.py`), returning a set of
`ToolChangeKind` (`text`, `schema_additive`, `schema_breaking`, `removed`, `reappeared`). `schema_additive` is decided
conservatively: the new schema equals the old one after removing properties that are new and not in `required`, at the
top level only. Anything else, including nested changes, `$ref`, `oneOf` and is `schema_breaking`.
For the output schema the direction turns: the client reads the result, so new result properties, required or not, and a
newly declared output schema are `schema_additive`; a removed or retyped property, or a dropped output schema, is
`schema_breaking`. *Alternative:* a full JSON Schema compatibility checker. Rejected for now: no maintained Python
library decides compatibility reliably, and a false "additive" is worse than a false "breaking".

**Acknowledgement state lives on `tools`:** `version` (the current version's number), `acknowledged_version` (int),
`changed_since` (timestamp, null when not changed) and `pending_changes` (JSON list of kinds). A classified change sets
`changed_since` if it was null and adds its kinds; acknowledging sets `acknowledged_version` to the current version and
clears the other two. Tool reads need no join to show the badge. `GET /changed-tools` lists the changed tools of every
server in one query, oldest change first; the server list counts them per server from it. *Alternative:* a changed-tool
count on the server read. Rejected: the server read is built from the server entity alone on every write, and a count
would need a query on each.

**The audit record is written by discovery in the same unit of work**, kind `tool_change`: `action` is the
classification joined with `+` (`text+schema_breaking`), `server_name` and `tool_name` are set, the endpoint and bundle
columns stay empty as on management records, and a new nullable `tool_version` column holds the version. No
definition text goes into the audit log, only names and kinds: the text is in the history, behind admin access.
*Alternative:* encode the version in `action`. Rejected: it would make `action` unfilterable.

**Retention: newest 50 versions per tool**, pruned in the same write. A server that puts a timestamp in a description
would otherwise grow the table by 48 rows a day per tool at the default refresh interval. 50 covers any realistic
review backlog.

**Routes** on the existing `ServerController` (api): `GET /upstreams/{name}/tools/{tool}/versions` (access `read`)
and `POST /upstreams/{name}/tools/{tool}:acknowledge` (access `upstreams:write`); `GET /changed-tools` (access
`read`) on a `ChangedToolController`. Each calls one method of a new `ToolHistoryService` (application,
`application/management/`).

**ADR-0070** records the history table, the conservative classification and the acknowledgement model.

## Risks / Trade-offs

- [An upstream that changes every sweep floods the audit log and the live log] → one record per changed tool per
  discovery only; the retention cap bounds the history; the badge shows one marker however many changes.
- [Conservative classification marks harmless schema edits as breaking] → accepted: today the next change only uses
  it to decide what to hold, and a false alarm costs one review.
- [Backfill on a large cache] → one `INSERT ... SELECT` in the migration; the table is small (one row per tool).

## Migration Plan

Migration `0019`, expand-only: add `tools.output_schema` (nullable JSON) and `tools.output_schema_captured` (false
for existing rows, true for new ones), create `tool_versions`, add the three columns to `tools` with defaults
(`acknowledged_version = 1`, `changed_since = null`, `pending_changes = []`), backfill version 1 from every tool's
current definition, add the nullable `audit_records.tool_version`, and add `tool_change` to the audit kind. Rollback
drops the table and columns; nothing else reads them.
