# ADR-0070: Every tool definition is kept, classified, and marked until an admin acknowledges it

**Status:** accepted · **Date:** 2026-12-15

## Context

Discovery caches each upstream tool and rewrites the cached definition when its hash moves (UPS-18). Clients are served
the new definition at the next `tools/list`, within one refresh interval (ADR-0038). Nothing kept the old definition,
so an admin could not see that a tool had changed, or how. A tool's description is the prompt of the model deciding
whether to call it, and an upstream that changes it after the tool was reviewed is the MCP "rug pull" (Invariant Labs,
2025; the OWASP MCP Security Cheat Sheet). The probe also dropped each tool's output schema, so the gateway neither
served it nor noticed a change to it. This is the first step of the *Tool integrity* roadmap theme; holding a change
back from clients is the next one.

## Decision drivers

- Every change an upstream makes to a tool is visible to an admin, with what it was before.
- What clients are served does not change in this step.
- A change that cannot carry injected text (a new optional argument) reads differently from one that can, or that
  breaks callers.
- No false alarm for every tool when the gateway is upgraded.
- The history stays bounded even for an upstream that changes a tool on every refresh.

## Decision

- **A `tool_versions` table beside `tools`.** Each new definition (title, description, input and output schema,
  annotations, hash) becomes a numbered version in the same write that updates the cached tool. The cached row stays
  the current version, so serving, curation and every join read it as before. The newest 50 versions of a tool are
  kept.
- **The output schema joins the definition.** The probe keeps it, the cache stores it verbatim, `tools/list` serves it,
  and the hash covers it, but only when a tool declares one, so a tool without one keeps its hash. Tools cached before
  the upgrade are marked as not having it captured; their next discovery records it as an unclassified version, with no
  change marker and no audit record.
- **Changes are classified in the domain, conservatively.** `text` for title, description or annotations;
  `schema_additive` only when the input schema gains top-level properties that are not required, or the output schema
  gains top-level properties or is newly declared; `schema_breaking` for any other schema change, nested ones
  included. A tool going stale is recorded as `removed` and coming back as `reappeared`.
- **A changed marker lives on the tool** (`changed_since`, `pending_changes`, `acknowledged_version`) until an admin
  acknowledges it, which records the current version as reviewed. The marker does not affect serving.
- **Each change writes an audit record of kind `tool_change`**, with the server, tool, version and kinds, and no caller;
  never the definition text. Acknowledging writes a `management` record, `tool.acknowledged`.

## Alternatives considered

- **Make `tools` append-only with a current flag.** Every read path and the `(server_id, name)` uniqueness would change
  for a feature no read path needs.
- **A full JSON Schema compatibility checker.** No maintained Python library decides compatibility reliably, and a
  false "additive" is worse than a false "breaking": the next step will hold breaking changes back.
- **Hash the output schema for detection but keep it out of `tools/list`.** It would detect changes to something no
  client sees, while clients that validate structured results would keep missing the schema.
- **Recompute hashes in the migration.** The migration cannot reach the upstreams, so it does not know their output
  schemas.
- **Push notifications (a webhook).** The management spec lists webhooks as out of scope; a poller filters
  `audit-records?kind=tool_change` or reads `/changed-tools`. A webhook is planned as its own change.

## Consequences

- Admins see a *changed* badge, a diff and an *Acknowledge* action in the admin app, and `GET /api/v1/changed-tools`
  lists every changed tool.
- Clients now receive `outputSchema` for tools that declare one, as the MCP specification defines it.
- The first discovery after the upgrade writes each tool once, to record its output schema or that it has none.
- A server that changes its code behind an unchanged definition is not detected: the history covers what a server says
  about its tools, not what they do.
