# Design

## Context

Approving a changed tool is `ToolHistoryService.acknowledge` (application layer): it sets the tool's acknowledged
version to its current one, invalidates the server's bundles when the tool was awaiting approval, writes a
`tool.acknowledged` management record and commits. The route is `POST /api/v1/upstreams/{name}/tools/{tool}:acknowledge`
in `ServerController` (api layer), with `upstreams:write` access. Single approval approves whatever the current version
is; it was reached from a dialog that has just shown that version.

The server page loads the server's tools (up to 200) into the *Tools* card (`UpstreamToolsCard.vue`), each with its
`version`, `changed` and `pending_changes`.

## Goals / Non-Goals

**Goals:** approve all changed tools of one server in one action, without approving anything the admin did not see.

**Non-Goals:** approval across servers (rejected by the issue's author, see D3); selecting a subset with checkboxes;
changing how single approval works.

## Decisions

### D1 The request names tools and versions, and is all or nothing

**Decision:** `POST /api/v1/upstreams/{name}/tools:acknowledge` takes `ToolAcknowledgeAll` (application schemas):
`tools: list[ToolVersionRef]`, each `{name, version}`, 1 to 500 entries, names unique. In one unit of work the service
reads the server, then every named tool: an unknown name raises `NotFoundError` naming it; a tool whose current
`version` differs raises `ConflictError` naming the tool, the version named and the current one. Only when every tool
passes does it approve them: each tool still marked changed is acknowledged and gets its `tool.acknowledged` record; a
tool not marked changed at the named version is skipped. The server's bundles are invalidated once if any approved tool
was awaiting approval. It returns the approved tools as `list[ToolRead]`. The route sits beside the single approval in
`ServerController`; the domain's `Tool.acknowledge` is reused unchanged.

**Rationale:** naming versions makes a stale screen safe: a tool that changed after the admin opened the confirmation
is refused instead of approved unseen. All or nothing keeps the outcome simple to show; a partial approval would leave
the admin guessing which tools are left. One audit record per tool keeps the trail identical to approving by hand, so
the audit log and its filters need nothing new.

**Alternatives considered:** approving every changed tool of the server without a list (approves whatever changed
since the page loaded); approving the valid ones and reporting the rest (harder to show, and the admin must look
again anyway); one audit record for the whole batch (a new record shape, and per-tool filtering would miss it).

### D2 The UI approves the list it showed

**Decision:** `UpstreamToolsCard.vue` shows *Approve all (n)* while any loaded tool is `changed`. The button opens a
modal that freezes the list at that moment: name, the change kinds with the same labels as the change badge, a
*breaking* mark for `schema_breaking`. Confirming sends exactly those names and versions, then invalidates the server's
tools, the changed-tools list, the server list, bundles and the catalogue, like single approval. A 409 shows its
message in the modal and refetches the tools, so the list shown is current; a second confirmation approves the new
list.

**Rationale:** the confirmation is the review step; it must name what is approved.

### D3 No approval across servers

**Decision:** no route and no UI approve tools of several servers. `GET /api/v1/changed-tools` and the *Upstreams*
list stay read-only. The spec states this as a requirement, so a later change has to remove it on purpose.

**Rationale:** approving is a review. One server's changes come from one upstream and are judged together ("this
release"); one click for every server would turn the review into a formality.

## Risks / Trade-offs

- [A server with more than 200 tools] → the card loads the first 200, and *Approve all* approves the changed tools
  among them; the rest stay changed and can be approved after. The request never approves what it does not name.
- [Large batches] → 500 tools per request at most; one unit of work, one commit.

## Migration Plan

None: no schema change. Rollback removes the route and the button.

## Open Questions

None.
