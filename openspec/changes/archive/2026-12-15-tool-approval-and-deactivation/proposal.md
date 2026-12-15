# Proposal

## Why

Since [detect-tool-definition-changes](../archive/2026-12-15-detect-tool-definition-changes/proposal.md) (#287), an
admin sees that an upstream changed a tool, but clients already got the new definition: a description carrying hidden
instructions reaches every model before anyone has read it, and so does a tool the upstream adds after it was reviewed.
An admin who wants an unread tool kept away from clients has no way to say so, and no way either to take a single tool
out of service for a while without deleting it and its curation. Both needs come down to one thing, a tool that exists
but is not served, with a reason an admin can see. A third need follows the same model: a server that keeps failing
still has its tools listed, so models keep calling tools that cannot answer. This change covers the second and third
changes of the v0.5 *Tool integrity* roadmap theme, "Review before serving" and "Temporary deactivation".

## What Changes

- A **tool approval policy** decides what clients are served while a tool's definition is unreviewed. Two modes:
  - `flag`: the new definition is served at once and the tool is only marked. Today's behaviour, and the default, so
    nothing changes on upgrade.
  - `require_approval`: the tool is not served at all, neither listed nor callable, until an admin approves it.
- A gateway-wide default is a runtime setting, `tool_approval_policy`, set on the admin app's *Settings* page. Each
  server may override it or inherit it, with a server field `tool_approval_policy` (`null` = inherit) that is part of
  the server's API representation and of the configuration document, so export, import and bootstrap carry it.
- **New tools need approval too.** A tool an upstream lists for the first time, after the server's first discovery,
  is recorded as a change of a new kind `added` and marked like a changed one: flagged under `flag`, not served under
  `require_approval`. The tools found by a server's first discovery are approved, since registering the server is the
  review. Tools cached before this change are approved.
- **Approving releases the tool**: it is the existing acknowledgement (`:acknowledge`), shown as *Approve* in the admin
  app. The policy is evaluated while serving, so changing the default or a server's value applies at once to tools
  already waiting.
- **Tool deactivation**, independent of changes: an admin can deactivate a single tool, which then is not served in
  any bundle until it is activated again, whatever its approval state. Curation, overrides and history are kept.
  Deactivation is operational state, not configuration: it is not exported, and an import or bootstrap does not change
  it. Each deactivation and activation is audited.
- **Automatic suspension of failing servers.** With the runtime setting `suspend_unhealthy_servers` on (default off), a
  server whose health turns `error` is not served in any bundle (tools, prompts and resources) until a probe reaches
  it again, which serves it again by itself. Discovery keeps probing it.
- A tool's read reports whether it is served and, if not, why: `served`, `awaiting_approval`, `deactivated`,
  `server_suspended` or `stale`. The admin app shows the reason as a badge.
- Every change to what clients are served (an approval, a policy change, a deactivation or activation, a server
  suspended or recovered) tells the clients of the affected bundles to list again.
- Out of scope:
  - A mode that keeps serving the previously approved definition until approval. It only hides the new description,
    while calls already run the upstream's new code, so it would look safer than it is.
  - A mode per kind of change, or a policy per bundle.
  - Approval for prompts and resources.
  - Deactivating a whole server by hand: disabling it as a member of each bundle does that today.
  - Deactivation for a period or until a time.
  - Validating each call's arguments against the upstream's current schema.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `upstreams`: adds UPS-46 (the approval policy: modes, the runtime default, the per-server override, evaluated while
  serving), UPS-47 (tools awaiting approval, new tools as `added` changes, approval) and UPS-48 (deactivating and
  activating a tool) and UPS-49 (suspending a server while its health is `error`).
- `admin-ui`: adds UI-16 (the policy and the suspension switch on the Settings page, the server's policy, why a
  tool is not served, *Approve*, and deactivate/activate per tool).

It also modifies UPS-44 (adds the change kind `added`) and UPS-45 (a changed tool's serving is unaffected only under
the `flag` policy).

## Impact

- Domain: `ToolApprovalPolicy` and its resolution against the default; `ToolServing` (why a tool is or is not served),
  computed in one place; the `added` change kind; deactivation state on tools; a server counts as suspended when the
  setting is on and its health is `error`.
- Serving: a presentation stage after the stale-tool filter, so the same rule governs `tools/list` and `tools/call`;
  a tool not served is refused like any unknown tool. A suspended server's prompts and resources are left out of the
  bundle's listings, and its reads are refused.
- Discovery: records first-seen tools after the first discovery as `added`; a change of a server's health between `ok`
  and `error` invalidates its bundles when suspension is on.
- Storage: migration 0020 adds `mcp_servers.tool_approval_policy` and `tools.deactivated_at`.
- Runtime config: the registry accepts a value chosen from a fixed list (until now only booleans and numbers).
- Management API: `tool_approval_policy` on the server upsert and read DTOs; `serving` on `ToolRead` and on the bundle
  curation read; `deactivated_at` on the tool read and `suspended` on the server read;
  `POST /api/v1/upstreams/{name}/tools/{tool}:deactivate` and `:activate` (access `upstreams:write`), each audited
  as a management record.
- Admin app: policy selects and the suspension switch, the serving badges, *Approve*, deactivate/activate on each tool,
  and the suspended mark on servers.
- ADR-0071: approval as a serving-time policy with two modes and no "hold", deactivation as operational state beside it,
  and suspension derived from health rather than stored.
- Resolves: second-brain tasks "bundlemcp Tool integrity 2: review before serving" and "3: temporary deactivation" of
  milestone *bundlemcp v0.5 Tool integrity*. No GitHub issue.
