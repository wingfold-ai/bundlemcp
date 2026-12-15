# Tasks

## 1. Domain (UPS-46, UPS-47, UPS-48, UPS-49)

- [x] 1.1 `ToolApprovalPolicy` StrEnum (`flag`, `require_approval`) with `effective(server_value, default)`;
  `McpServer.tool_approval_policy: ToolApprovalPolicy | None`.
- [x] 1.2 `deactivated_at` on `Tool`.
- [x] 1.3 `ToolChangeKind.ADDED`; `sync_tools` records a first-seen tool as `added` and marks it changed, except on the
  server's first successful discovery.
- [x] 1.4 `ToolServing.of(server, tool, default)` with its precedence; `ServingGate` in place of `StaleToolFilter`;
  `ToolChain.for_endpoint` takes the default policy; unit tests for every reason and the precedence.

## 2. Runtime settings (UPS-46, UPS-49)

- [x] 2.1 The config registry accepts a `StrEnum` value type, coercing only its values;
  `RuntimeSettings.tool_approval_policy` defaults to `flag`; another value answers 422;
  `suspend_unhealthy_servers` defaults to `false`.
- [x] 2.2 A `config:tool_approval_policy` or `config:suspend_unhealthy_servers` invalidation reloads the setting and
  invalidates every bundle.

## 3. Persistence

- [x] 3.1 Row columns `mcp_servers.tool_approval_policy` and `tools.deactivated_at`; the repositories map them.
- [x] 3.2 Migration 0020 and its downgrade; migration test.

## 4. Application and API

- [x] 4.1 Every chain builder passes the default from the runtime config snapshot.
- [x] 4.2 `tool_approval_policy` on `ServerUpsert` and `ServerRead` and in the configuration document (export, import,
  bootstrap); a change to it invalidates the server's bundles without probing.
- [x] 4.3 `serving` on `ToolRead` and `BundleToolRead`; `deactivated_at` on `ToolRead`; `suspended` on `ServerRead`.
- [x] 4.4 Acknowledging a tool that was awaiting approval invalidates the server's bundles.
- [x] 4.5 `ToolAvailabilityService` and the routes `upstreams/{name}/tools/{tool}:deactivate` / `:activate`
  (`upstreams:write`), audited as `tool.deactivated` and `tool.activated`; approval leaves deactivation alone.
- [x] 4.6 Suspension: a server's health moving between `ok` and `error` invalidates its bundles when
  `suspend_unhealthy_servers` is on; a suspended server's prompts and resources are left out of its bundles' listings
  and reads; discovery keeps probing it.
- [x] 4.7 API tests for every scenario of UPS-46 to UPS-49: listing and calling under both policies, a new
  tool, a new server's first discovery, a policy change on tools already waiting, approval and its notification, a
  server override, 422 on an unknown mode, tool deactivation with curation kept, approval not activating, the audit
  records, an import leaving deactivation as it was, suspension on error and recovery on a successful probe, and
  suspension off by default.

## 5. Web app (UI-16)

- [x] 5.1 `npm run openapi`.
- [x] 5.2 Settings page: a select with *Flag* and *Require approval* and their explanations; the
  `suspend_unhealthy_servers` switch.
- [x] 5.3 Server detail page: the policy select with *Inherit (currently …)*; *Deactivate* / *Activate* for each tool;
  the server list and the detail page mark a suspended server.
- [x] 5.4 Badges by `serving` in the tools card and the curation table; the change dialog's *Approve* and its wording
  for a tool awaiting approval and for an `added` tool; unit tests and an end-to-end scenario for UI-16.

## 6. Decision and docs

- [x] 6.1 ADR-0071: approval as a serving-time policy with two modes and why there is no "hold"; tool deactivation
  as operational state outside the configuration document; suspension derived from health.
- [x] 6.2 Docs: approval and deactivation in the servers guide (including that approval reviews what a server says,
  not what it does), both settings in the configuration reference, the new audit actions, the glossary, the roadmap.

## 7. Gates

- [x] 7.1 `uv run pytest -q`, `uv run ruff check .`, `uv run rumdl check .`, `uv run lint-imports`.
- [x] 7.2 `python3 tools/check_docs_links.py`, `check_docs_symbols.py`, `check_docs_settings.py`, `check_adr_graph.py`,
  `python3 tools/check_spec_ids.py`, `openspec validate --all --strict`.
- [x] 7.3 `cd apps/web && npm run openapi` leaves no diff; web typecheck and tests pass.
