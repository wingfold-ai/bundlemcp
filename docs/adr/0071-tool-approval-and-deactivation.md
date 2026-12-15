# ADR-0071: Tool approval is a serving-time policy; deactivation and suspension sit beside it

**Status:** accepted · **Date:** 2026-12-15

## Context

ADR-0070 made every change an upstream makes to a tool visible, but clients were still served the new definition at
once: a description carrying hidden instructions reached every model before an admin had read it, and so did a tool an
upstream added after it was reviewed. Admins also had no way to take a single tool out of service without deleting it
and its curation, and a server that kept failing still had its tools listed, so models kept calling tools that could
not answer. These are the second and third steps of the *Tool integrity* roadmap theme.

## Decision drivers

- An admin can choose, gateway-wide and per server, whether an unreviewed tool reaches clients.
- Nothing changes on upgrade until an admin chooses otherwise.
- "Why is this tool not served?" has one answer, the same in serving, in the API and in the admin app.
- A change to what is served reaches every client on every replica at once.
- An import or bootstrap never undoes an operational decision.

## Decision

- **Two policies, evaluated while serving.** `flag` (default) serves a changed tool and marks it; `require_approval`
  serves it only once an admin approves it, which is the existing acknowledgement. The default is the runtime setting
  `tool_approval_policy`; a server may set its own (`null` inherits). The policy is not stored on the change: one
  domain rule, `ToolServing.of(server, tool, settings)`, decides at list and call time, so a policy change applies at
  once to tools already waiting. A `ServingGate` at the head of the tool chain replaces the stale-tool filter and
  drops every tool that is not served.
- **No "hold" mode.** Serving the previously approved definition until approval would hide the new text while calls
  still run the upstream's new code; it would look safer than it is.
- **A new tool is a change.** A tool first listed after the server's first discovery is recorded as a change of kind
  `added`; the tools of the first discovery start approved, since registering the server is their review.
- **Deactivation is operational state, not configuration.** `tools.deactivated_at`, set and cleared by two actions,
  each audited. Discovery never writes it, the configuration document does not carry it, and approving a change does
  not clear it.
- **Suspension is derived from health, not stored.** With `suspend_unhealthy_servers` on, a server whose
  `health_status` is `error` is not served (tools, prompts and resources). Turning the setting off serves every server
  again, and nothing has to be cleared when a server recovers. A move of health into or out of `error` invalidates the
  server's bundles while the setting is on.
- **One precedence for the reason reported:** `server_suspended`, `deactivated`, `stale`, `awaiting_approval`.
- **Notifications ride the existing bundle invalidation.** Approving a waiting tool, a server policy change, every
  deactivation or activation and a suspension move invalidate the server's bundles; changing either setting
  invalidates every bundle.

## Alternatives considered

- **Decide at discovery and store a "withheld" flag.** A policy change would need every changed tool rewritten, and
  would not reach tools already waiting until their next discovery.
- **A policy per kind of change, or per bundle.** More choices than the reviews they would save; the change kinds stay
  visible in the dialog either way.
- **A stored `suspended_at`.** It would duplicate `health_status` and need clearing on every recovery path.
- **Suspension on by default.** Upgrading would hide every server already in error.
- **Manual deactivation of a whole server, for a period or until a time.** Disabling a server as a bundle member
  already takes it out of a bundle; timed deactivation needs a scheduler for a case no one asked for yet.

## Consequences

- Under `require_approval` a client that listed tools before a change and calls the tool after it is refused as an
  unknown tool; the list-changed notification lets well-behaved clients notice first.
- A suspended server gets no live calls, so it is served again only after a probe: at the latest one discovery
  refresh interval after it recovers.
- A flapping server makes clients re-list on each move; `server_error_attempts` already damps the move to `error`.
- Approval reviews what a server says about its tools, not what they do.
