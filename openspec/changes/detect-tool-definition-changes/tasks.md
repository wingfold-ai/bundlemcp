# Tasks

## 0. Output schema (UPS-21, UPS-18)

- [x] 0.1 `output_schema` on `ProbedTool` (filled by the probe), `Tool`, `ToolRow`, `ListedTool` and `ToolRead`;
  `tool_schema_hash` covers it; the `tools/list` entry carries `outputSchema` when set.
- [x] 0.2 `output_schema_captured` on `Tool`: the first discovery of an uncaptured tool updates it silently.
- [x] 0.3 Test that `structuredContent` of a call reaches the client unchanged, and the output-schema round trip.

## 1. Domain (UPS-43, UPS-44)


- [x] 1.1 `ToolVersion` entity and `ToolChangeKind` enum in `domain/servers/`; `Tool` gains `acknowledged_version`,
  `changed_since` and `pending_changes`, and a `version` property for its current version number.
- [x] 1.2 `sync_tools` returns `StagedTool` entries (tool, previous definition, transition `new`, `redefined`, `stale`,
  `reappeared`) instead of bare tools; `ToolSync.changed` keeps its meaning.
- [x] 1.3 `classify_tool_change(previous, current)` in `domain/servers/tool_change_classifier.py`: `text`,
  `schema_additive` only for new top-level input properties outside `required` or new top-level result properties
  (or a newly declared output schema), `schema_breaking` for everything else.

## 2. Storage

- [x] 2.1 Migration `0019`: `tools.output_schema` and `tools.output_schema_captured`; table `tool_versions` (tool id
      with cascade delete, version, title, description, input and output schema, annotations, hash, kinds, first seen;
      unique per tool and version), the three `tools` columns, the nullable `audit_records.tool_version`, the
      `tool_change` audit kind, and the version-1 backfill.
- [x] 2.2 `ToolVersionRow`, the `ToolVersionRepository` contract in `application/contracts/persistence/`, its Postgres
  adapter and memory fake, reachable from the `UnitOfWork`; pruning to the newest 50 per tool.

## 3. Discovery and audit (UPS-18, UPS-44, OPS-18)

- [x] 3.1 The discovery service writes a version for each `redefined` and `new` tool, classifies each change, updates
  the acknowledgement state, and writes one `tool_change` audit record per changed tool, all in the probe's unit of
  work; logs `discovery.tool_changed`.
- [x] 3.2 `AuditKind.TOOL_CHANGE`, `tool_version` on the audit record entity, read schema and CSV export; the
  `kind` filter accepts it.

## 4. Management API (UPS-43, UPS-45)

- [x] 4.1 `ToolHistoryService` in `application/management/` with `versions(server, tool)` and
  `acknowledge(server, tool, principal)`, the latter writing a `management` record `tool.acknowledged`.
- [x] 4.2 `ToolVersionRead`; `changed`, `changed_since`, `pending_changes`, `version`, `acknowledged_version`,
      `output_schema` and `server_name` on `ToolRead`; the change fields on the bundle curation read;
      `GET /changed-tools` across servers, from which the server list counts changed tools.
- [x] 4.3 Routes `GET /upstreams/{name}/tools/{tool}/versions` (`read`) and
      `POST /upstreams/{name}/tools/{tool}:acknowledge` (`upstreams:write`) on `ServerController`;
      `ChangedToolController` for `/changed-tools`.

## 5. Tests

- [x] 5.1 `tests/domain/`: the classifier cases of UPS-44 (text, additive, newly required, type change, nested change,
  result property added and removed, output schema dropped, combined); `sync_tools` transitions.
- [x] 5.2 `tests/application/`: discovery writes a version and an audit record per change, none on an unchanged run,
  `removed` and `reappeared` records without versions, retention at 50 (UPS-43, UPS-44, OPS-18).
- [x] 5.3 `tests/api/`: versions listing, acknowledgement clears the marker and is audited, access of both routes,
  `tools/list` unchanged for a changed tool (UPS-45).
- [x] 5.4 Migration test: the backfill gives every existing tool version 1, acknowledged; the first discovery after
  it records an output schema without a change (UPS-18).

## 6. Web app (UI-15)

- [x] 6.1 Regenerate `apps/web/openapi.json` and `apps/web/types/api.d.ts`.
- [x] 6.2 *changed* badge with classifications in `UpstreamToolsCard.vue` and `BundleToolCuration.vue`; changed count
  on the server list from `/changed-tools`.
- [x] 6.3 Diff dialog (text diff of title and description, structural diff of schema and annotations) with
  *Acknowledge*, shown only to callers with `upstreams:write` (the pages are admin-only, and an admin session has every
  access); component tests and an end-to-end test of UI-15.

## 7. Decision and docs

- [x] 7.1 ADR-0070: tool definition history, conservative classification, acknowledgement model.
- [x] 7.2 Docs: changed tools on the upstream and curation pages, the `tool_change` kind on the audit page, the
  glossary (*changed tool*), and the roadmap, whose *In progress* column lists open changes on its own.
- [x] 7.3 Update the stale sentence in UPS-23 that per-call connections never receive `list_changed` (pooled sessions
  since ADR-0054). ADR-0038 stays as recorded: ADRs are append-only, and ADR-0054 already supersedes ADR-0012.

## 8. Gates

- [x] 8.1 `uv run pytest -q`, `uv run ruff check .`, `uv run rumdl check .`, `uv run lint-imports`.
- [x] 8.2 `python3 tools/check_docs_links.py`, `check_docs_symbols.py`, `check_docs_settings.py`,
  `check_adr_graph.py`, `python3 tools/check_spec_ids.py`, `openspec validate --all --strict`.
- [x] 8.3 `cd apps/web && npm run openapi` leaves no diff; web typecheck and tests pass.
