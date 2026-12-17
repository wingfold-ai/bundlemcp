# Proposal

## Why

Changed tools ([UPS-47](../../specs/upstreams/spec.md)) can only be approved one at a time: open the tool's *changed*
badge, then *Approve*. A server that changes many tools at once, through an upstream release that rewrites many
descriptions or a gateway upgrade that re-records every tool, costs one approval per tool. An upgrade recently marked
146 tools on 9 servers changed, 83 of them on one server. Resolves GitHub issue #301.

## What Changes

- **Approve all changed tools of one server (new, UPS-50).** `POST /api/v1/upstreams/{name}/tools:acknowledge` takes
  the tools to approve, each with the version the admin saw, and approves all of them or none. A listed tool whose
  definition changed again since, or that the server does not have, refuses the whole request, so nothing is approved
  that nobody saw. Each approved tool writes its own `tool.acknowledged` audit record, exactly as a single approval
  does. It needs the same access as approving one tool.
- **No approval across servers.** There is deliberately no gateway-wide approve-all, in the API or the admin UI: the
  cross-server list of changed tools stays read-only. Approving everything at once would make the review meaningless;
  one server's changes arrive together and are judged together.
- **Admin UI (UI-19).** The *Tools* card on a server's page offers *Approve all* while the server has changed tools.
  Its confirmation lists every tool it will approve with the kinds of change, breaking changes marked, and approves
  exactly that list.
- **Docs**: *Changed tools* in `docs/manage/servers.md`, with the route in its route table.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `upstreams`: adds UPS-50 (approving every changed tool of one server).
- `admin-ui`: adds UI-19 (*Approve all* on the server's *Tools* card).

## Impact

- **API:** new `POST /api/v1/upstreams/{name}/tools:acknowledge` with a request and a response DTO; OpenAPI
  regenerates.
- **Code:** `ToolHistoryService` gains the bulk approval; `ServerController` the route; `UpstreamToolsCard.vue` the
  action and its confirmation.
- **Schema:** none.
- **ADR:** none; the decision against a cross-server approval is recorded in the spec and the docs.
