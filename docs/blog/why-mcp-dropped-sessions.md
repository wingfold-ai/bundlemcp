---
title: "MCP sessions: what they were and why the protocol dropped them"
description: How a server restart can cost an AI assistant its tools, what MCP 2026-07-28 changed about that and what to check in your own setup.
summary: >-
  MCP 2026-07-28 removed sessions, which lived in the memory of one server instance and could break clients
  after every restart. This post explains why the protocol dropped them, what replaced them and what to check in
  your own setup.
date: 2026-12-03
author: Marius Högger
---

<script setup>
import McpRevisionTimeline from "./components/McpRevisionTimeline.vue";
</script>

AI assistants such as Claude, ChatGPT or a coding agent in the terminal can do more than answer questions. They can
look up a bug in an issue tracker, read a file or query a database. They reach these tools through MCP, the Model
Context Protocol, an open standard for how an assistant talks to a program that offers tools. In MCP the assistant is
called the client. The program that offers the tools is called the MCP server, or server for short. Because every
assistant and every MCP server speak the same protocol, one server works with all of them.

Take a development team that runs an MCP server for its issue tracker, the system where it records bugs and tasks.
Through that server a developer's coding agent can list the open bugs and update them. One morning the team installs an
update on the MCP server. The server is back within seconds. The developer, who works with Cursor's command-line agent,
has nevertheless lost every issue-tracker tool and gets them back only after restarting the agent. The cause is a part
of MCP called the session.

Version [2026-07-28](https://modelcontextprotocol.io/specification/2026-07-28) of MCP
removed sessions. MCP names its versions after their release date, so this post calls the versions before
it, [2025-03-26](https://modelcontextprotocol.io/specification/2025-03-26),
[2025-06-18](https://modelcontextprotocol.io/specification/2025-06-18) and
[2025-11-25](https://modelcontextprotocol.io/specification/2025-11-25),
the <Badge type="warning" text="handshake" /> versions, after the way they open a connection. It
calls [2026-07-28](https://modelcontextprotocol.io/specification/2026-07-28) and later versions that keep its rules
the <Badge type="info" text="stateless" /> versions, after the
[changelog](https://modelcontextprotocol.io/specification/2026-07-28/changelog)'s own summary, "Make MCP stateless".

## What a session was

Over HTTP, MCP uses a transport called Streamable HTTP. In the handshake versions a connection starts with an
`initialize` request. The client names its protocol version and its capabilities, meaning the optional MCP features it
supports. The server usually answers with a session ID in the `Mcp-Session-Id` header. The client then sends that ID
with every later request, so the server does not need the version and capabilities again.

The session is the agreement from this handshake, which the server remembers under the ID. The server can tie more to it
over time. One example is an open channel for change notices, the messages that tell a client "my tools changed". The
client opens it as a separate HTTP GET request that the server keeps open as a stream of server-sent events, a standard
way for a server to push messages over one open HTTP response. Another example is a tool list adapted to what the client
did before. A database server could offer a `query` tool only after the client had called `connect_database` in the same
session. The session ID is only the key to all of this. It is worth something as long as the server still holds what the
key opens.

<LikeC4Diagram
  view="sessionCheckIn"
  caption="The client opens a session with initialize (1) and the server keeps it in its own memory (2). Every
    later call carries the session ID (3), which the server looks up in that memory (4)."
/>

## How a server loses a session

The first way is a restart. A server built on the official TypeScript SDK, the library many servers are built on, keeps
its sessions in the memory of the running process by default. Memory is cleared when the process stops. Every update,
crash or redeploy therefore deletes every session at once.

The second way comes with growth. A busy server runs as several instances of the same program, often on several
machines, behind a load balancer that spreads the incoming requests across them. A service handles more users that way
and keeps running when one instance fails. What one instance remembers, however, the others do not know. For sessions
that leaves two options. The load balancer can send every request of a session to the instance that issued it, which is
called sticky routing. Or the instances can share one store for their sessions, a database outside the program that
every instance reaches. This post calls that a shared store.

<LikeC4Diagram
  view="scaleSticky"
  caption="Sticky routing: the load balancer sends every request of session 7f3a to instance A, which issued
    it. Other sessions go to instance B."
/>

<LikeC4Diagram
  view="scaleShared"
  caption="A shared store: the request for session 7f3a may reach any instance, here B, because each instance
    looks the session up in a store outside the program."
/>

The [proposal that introduced Streamable HTTP](https://github.com/modelcontextprotocol/modelcontextprotocol/pull/206)
allowed a shared store, but the TypeScript SDK offers none. MCP changes are proposed as SEPs, short for Specification
Enhancement Proposals. [SEP-2567](https://modelcontextprotocol.io/seps/2567-sessionless-mcp), one of the proposals
behind the change, notes that the SDK "provides no public API for reconstructing a session on a different node". Servers
built on it that scaled out therefore needed sticky routing.
[NGINX Plus](https://community.f5.com/kb/technicalarticles/mcp-session-affinity-with-f5-nginx-plus/341961), for example,
can route requests by session ID. [SEP-2575](https://modelcontextprotocol.io/seps/2575), the proposal that removed
sessions, counts that among "complex and fragile solutions like sticky sessions" and names the price: "if the specific
server instance handling a client session fails, that session state is lost."

A restart and a lost instance end the same way. The server is running again, but the client still holds an ID the server
no longer knows. For that moment the
[Streamable HTTP spec](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports)
of version [2025-11-25](https://modelcontextprotocol.io/specification/2025-11-25) sets two status codes:

| The request carries | The server answers | What the client should do |
| --- | --- | --- |
| An unknown or expired session ID | `404 Not Found` (required) | Send `initialize` again and use the new session ID |
| No session ID, where the server needs one | `400 Bad Request` (recommended) | Fix the request, a new session will not help |

Only the 404 tells the client that a new handshake will help. A client that follows the rule loses one request. A client
that ignores it keeps failing until it is restarted.

<LikeC4Diagram
  view="sessionLost"
  caption="A client that follows the spec: the restarted server answers 404 (2), the client opens a new session
    (3, 4) and the call succeeds (5, 6)."
/>

<LikeC4Diagram
  view="sessionLostIgnored"
  caption="A client that ignores the 404 sends the forgotten session ID again and fails on every call until it
    is restarted."
/>

## Which clients recover

What a lost session costs a user therefore depends on the client. The table lists what public reports show for
handshake connections up to December 2026:

| Client | After a lost session | Source |
| --- | --- | --- |
| Claude Code | <span class="status ok">recovers</span> | [Anthropic maintainer, May 2026](https://github.com/anthropics/claude-code/issues/55970) |
| VS Code | <span class="status ok">recovers</span> on its next request | [VS Code team, July 2025](https://github.com/microsoft/vscode/issues/253854) |
| Cursor editor | <span class="status ok">recovers</span> | [Cursor forum, May 2026](https://forum.cursor.com/t/cursor-mcp-client-does-not-restart-session-on-404-session-not-found/161132) |
| claude.ai | <span class="status ok">recovers</span> on a 404, not on a 400. In chat it opens a new session for nearly every call | [GitHub issues, April 2026](https://github.com/anthropics/claude-code/issues/48557), [chat](https://github.com/anthropics/claude-ai-mcp/issues/583) |
| Cursor command-line tool | <span class="status fail">fails</span> until restarted | [Cursor forum, staff reply May 2026, user report September 2026](https://forum.cursor.com/t/cursor-mcp-client-does-not-restart-session-on-404-session-not-found/161132) |
| TypeScript SDK client | <span class="status fail">fails</span> | [#1708](https://github.com/modelcontextprotocol/typescript-sdk/issues/1708), [#3056](https://github.com/modelcontextprotocol/typescript-sdk/issues/3056), open |
| Python SDK client | <span class="status fail">stops with an error</span> | [#1676](https://github.com/modelcontextprotocol/python-sdk/issues/1676), open |
| ChatGPT connector | <span class="status none">new session per call</span> | [OpenAI forum](https://community.openai.com/t/connector-tool-calls-generating-fresh-mcp-session-each-invocation/1364975) |
| Claude Desktop | <span class="status none">no public data</span> | |

The SDK rows matter beyond the SDKs. Apps that talk to servers through these SDK clients inherit the failure unless
their developers handle the 404 themselves. The same goes for gateways, which the next section covers. The three issues
were still open in December 2026.

The claude.ai row shows that a server can cause the failure too. In April 2026 a user found claude.ai stuck on a server
that answered a lost session with 400 instead of 404. claude.ai starts a new session only on a 404, so it kept failing.
A server that picks the wrong status code breaks even a client that follows the spec.

The chat behaviour of claude.ai and ChatGPT explains why users of chat windows rarely see the problem. A client that
opens a new session before nearly every tool call leaves no session time to go stale. That is no fix, though. Each new
session repeats the handshake and fetches the tool list again,
[SEP-2567](https://modelcontextprotocol.io/seps/2567-sessionless-mcp) notes, "even when the server's tool set is fixed
at build time and never changes, which is the common case". For an assistant that starts many short-lived helper agents,
that overhead "can exceed the protocol traffic of the actual tool calls." A client that starts over before every call
would also never see the `query` tool from the [database example above](#what-a-session-was), which the server offers
only after `connect_database`.

## Gateways are hit hardest

An MCP gateway sits between assistants and many tool servers and offers all their tools through one connection. Towards
each server behind it the gateway is itself a client, so it holds a session at each of them. A restart of any one of
those servers can break calls through the gateway. [SEP-2567](https://modelcontextprotocol.io/seps/2567-sessionless-mcp)
calls gateways "the hardest-hit category".

[metamcp](https://github.com/metatool-ai/metamcp), a widely used open-source gateway, shows how this plays out. It keeps
its sessions in a
[map in its process memory](https://github.com/metatool-ai/metamcp/blob/05818ec2767b946f98d280ae9cefa401f0362d62/apps/backend/src/lib/session-lifetime-manager.ts),
the SDK's standard pattern, which was still the case in December 2026. Towards assistants it answers an unknown session
with the required 404, so clients that follow the rule recover.

The trouble was on the other side: the connection from metamcp to the servers behind it, where metamcp is the client. In
[PR #283](https://github.com/metatool-ai/metamcp/pull/283) an operator reported "~8k failed tool calls over a few hours"
after a server behind metamcp restarted. metamcp kept sending the forgotten session ID until metamcp itself was
restarted. For all that time the tools of that server stayed unreachable, although the server was running again. The
fix was merged in June 2026 but was in no [tagged release](https://github.com/metatool-ai/metamcp/releases) by December.
Both halves of the problem come from the SDK's defaults: sessions in the memory of one process and a client that does
not start a new session on its own. Any gateway built on those defaults has the same weakness.

## Why the protocol dropped sessions

The proposals behind [2026-07-28](https://modelcontextprotocol.io/specification/2026-07-28) give two reasons. Sessions
tie a client to the one instance that holds its session, which makes a busy server hard to spread across instances.
[SEP-2575](https://modelcontextprotocol.io/seps/2575) calls that "the most critical issue".
[SEP-2567](https://modelcontextprotocol.io/seps/2567-sessionless-mcp) adds that "after more than a year in the spec,
sessions have not converged on a consistent meaning across clients." The
[official announcement](https://blog.modelcontextprotocol.io/posts/2026-07-28/) puts the goal in one sentence:

> Any request can now land on any server instance behind a plain round-robin load balancer without needing shared
> storage.

Round-robin means the load balancer hands requests to the instances in turn, without looking inside them. Sticky routing
and a shared session store become unnecessary, because no instance holds anything the others lack.

<LikeC4Diagram
  view="scaleStateless"
  caption="The stateless versions: each request carries what the server needs in _meta, so the load balancer
    can hand it to any instance without a lookup."
/>

## What replaced the session

Everything the handshake used to settle now travels with each request or moves somewhere else:

| What the handshake settled | Where it lives in the stateless versions |
| --- | --- |
| Protocol version and capabilities | A `_meta` field in every request, with the version also in a header |
| What the server offers | `server/discover`, which a client may call but does not have to |
| How long a client may cache a tool list | A freshness hint in milliseconds (`ttlMs`) on every tool list |
| Change notices on a GET stream | One long-lived `subscriptions/listen` request |
| A question to the user on an open call (elicitation) | An `input_required` result and a retry |
| State a task builds up | An ordinary tool argument, such as a `basket_id` |

Each request names its protocol version and capabilities in `_meta`. The headers `MCP-Protocol-Version`, `Mcp-Method`
and `Mcp-Name` repeat the version, the method and, for a tool call, a prompt or a resource read, the name it is about. A
proxy or load balancer can then route the request without parsing its body.
[SEP-2575](https://modelcontextprotocol.io/seps/2575) states the consequence for servers: they "MUST NOT infer
capabilities from prior requests", since the previous request may have reached a different instance.

Two rows of the table need a word more. A change notice now arrives as `notifications/tools/list_changed` on the
client's `subscriptions/listen` request. The client then fetches the list again. A server that needs input from the
user during a call, a feature called elicitation, ends the call with an `input_required` result. The client then sends
the same call again, this time with the user's reply attached. Because that retry carries everything, any instance can
finish it.

### Tool lists

A server can still change its tools over time. It may also show different tools to different callers, based on the
credentials each request carries. What it may no longer do is change the list because of what a client did before. The
[tools spec](https://modelcontextprotocol.io/specification/2026-07-28/server/tools) says the list "MUST NOT vary
per-connection or as a side effect of other requests on the connection." Without a session there is no connection a
changed list could belong to. The next request may also reach an instance that never saw the earlier one. Credentials
may matter, the spec explains, because they are "per-request input, not connection state". A list that depends only on
the request is also one a client can safely cache.

The rule ends the `connect_database` example. A server can no longer grow its tool list as a conversation explores.
[SEP-2567](https://modelcontextprotocol.io/seps/2567-sessionless-mcp) rewrites that example with `query` and
`list_tables` tools that are always offered and take a `connection_id`. What changes during a conversation now has to
live inside tools that stay fixed. Taken to its end, a server could offer one tool that lists the actions currently
available and a second tool that runs one of them by name with free-form arguments. Exploring stays possible, but
actions reached this way lose what a listed tool has: a schema the client knows in advance.

### State in tools

Data a tool needs across calls becomes an argument.
[SEP-2567](https://modelcontextprotocol.io/seps/2567-sessionless-mcp)'s example is a shop: `create_basket()` returns a
`basket_id` that the assistant passes into every later call about that basket. Any instance can answer those calls, as
long as the basket lives in storage all instances reach, as a web shop's data already does. The ID opens nothing by
itself. A server that checks who is calling still does so on every call, whatever ID it receives.

A `basket_id` does the job a session ID did: it names state the server keeps. The difference is where it lives. A
session ID was part of the protocol, so every client and every server had to handle it, even a server with nothing to
remember. A `basket_id` is an ordinary tool argument. Only a tool that needs state introduces one. The assistant sees it
like any other value.

That is also what "stateless" means here. [Cloudflare](https://blog.cloudflare.com/mcp-v2/) sums it up as "There is no
protocol session to store." The protocol keeps nothing between requests by default. Asked whether MCP is now stateless,
[SEP-2575](https://modelcontextprotocol.io/seps/2575) answers: "Not entirely (hence 'by default')." State that a task
needs, like the basket, stays with the tool, whose developers decide where to store it.

## Handshake and stateless side by side

Servers could adopt [2026-07-28](https://modelcontextprotocol.io/specification/2026-07-28) from release day, when the
main official SDKs supported it, partly as betas. A stable TypeScript client followed in October 2026. Clients move one
by one. [Claude Code](https://github.com/anthropics/claude-code/blob/main/CHANGELOG.md) has negotiated
[2026-07-28](https://modelcontextprotocol.io/specification/2026-07-28) by default with HTTP servers on every install
since version 2.1.274 of 16 September 2026. It has done the same with local servers since October. On 21 September 2026
[Cursor staff wrote](https://forum.cursor.com/t/mcp-client-cannot-connect-to-modern-only-2026-07-28-streamable-http-servers-legacy-initialize-rejected/172536)
that its client "currently speaks the [2025-11-25](https://modelcontextprotocol.io/specification/2025-11-25) revision
and earlier" and added: "No timeline at the moment!" For VS Code and Claude's other apps no newer public statement
exists than [Zuplo's compatibility matrix](https://zuplo.com/learn/mcp/compatibility), last checked for clients on 31
July 2026, which lists them on the handshake versions. For ChatGPT it lists no protocol version at all.

<McpRevisionTimeline />

A server that wants to reach every client keeps a handshake version next to the stateless one, which the spec allows. A
client that speaks both tries the stateless form first and falls back to `initialize` when the server refuses it, as the
[2026-07-28 transport spec](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/streamable-http)
describes. Sessions stay a problem for server operators until their clients move.

A gateway can carry the handshake versions on behalf of the servers behind it. It speaks both kinds of version towards
the clients and towards the servers behind it. A server that speaks only
[2026-07-28](https://modelcontextprotocol.io/specification/2026-07-28) can then serve a client that knows only the
handshake. The sessions such a client needs live in the gateway. That moves the restart problem to the gateway, where
sessions kept in the gateway's own memory would lose every session on each restart. The store has to live outside the
gateway process, in a database that every gateway instance reaches and that keeps running while the instances restart.

:::: info How we do it in bundlemcp
bundlemcp is an open-source MCP gateway. We decide per request. A request whose `_meta` names a stateless version is
stored nowhere and gets no session ID. A handshake request loads its session from a shared store outside the gateway,
which every instance reads. Any instance can therefore continue a session, including the same instance after a restart.
We keep the session IDs we hold at the servers behind us in the same store, so a gateway restart costs none of those
either. When a server behind us restarts and answers 404, we open a new session with it and send the request once more,
so a restarted server does not leave its tools unreachable. A client gets a 404 only for a session that has really
expired.

<LikeC4Diagram
  view="sessionTranslation"
  caption="bundlemcp between the versions: a handshake client sends its session ID to the gateway (1), which
    keeps the session in the shared store (2) and calls the stateless server with _meta (3)."
/>

On the local Docker Compose stack from our [quickstart](https://github.com/wingfold-ai/bundlemcp#quickstart) a session
survives a gateway restart: open a session, restart the gateway, then reuse the old session ID. The last request
answers with the three tools behind the demo endpoint (`echo__echo`, `echo__reverse` and `echo__shout`) on the session
opened before the restart. A session ID the gateway never issued still gets 404, so a client that sends a wrong ID
learns that it has to start a new session.

::: details The commands, ready to run
```sh
# Start the stack (repo root)
docker compose -f deploy/docker-compose.yml up -d --wait

# Open a session on the demo endpoint (it serves the stack's echo server) with the stack's dev key
KEY=bmcp_sk_devservicekey000000000000000000000000
SID=$(curl -si http://localhost:8000/demo/mcp \
  -H "Authorization: Bearer $KEY" -H 'Content-Type: application/json' \
  -H 'Accept: application/json, text/event-stream' \
  -d '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-11-25","capabilities":{},"clientInfo":{"name":"demo","version":"0"}}}' \
  | awk 'tolower($1)=="mcp-session-id:" {print $2}' | tr -d '\r')

# Restart the gateway and wait until it reports ready again
docker compose -f deploy/docker-compose.yml restart gateway
docker compose -f deploy/docker-compose.yml up -d --no-deps --wait gateway

# Same session ID, no new initialize
curl -s http://localhost:8000/demo/mcp -H "Authorization: Bearer $KEY" -H "Mcp-Session-Id: $SID" \
  -H 'MCP-Protocol-Version: 2025-11-25' -H 'Content-Type: application/json' \
  -H 'Accept: application/json, text/event-stream' \
  -d '{"jsonrpc":"2.0","id":2,"method":"tools/list","params":{}}'
```
:::

Three limits remain. The default stack runs a single gateway instance, so new requests fail for a few seconds while it
restarts. Calls already running finish first. A client that keeps a GET stream open for change notices has to open it
again after the restart. If the shared store itself loses its data, every session is gone. Clients then get an ordinary
404, which helps only the clients that act on it.
::::

## What the change says about MCP

The most striking thing about this change is its cause. The cost of tying clients to instances was real, but the spec
had a remedy for it: a shared store. The most used SDK offered no way to build one. The tools lost after a restart had a
remedy too, the 404 rule, which many clients, the SDK's own among them, ignore. MCP changed the protocol largely because
too few implementations used the remedies it already had.

The same weakness shows in how much of MCP is optional. A client may or may not support elicitation, sampling (letting a
server use the client's language model) or change notices. That openness undercuts the point of a protocol. A server
cannot rely on a client having the features it needs, so it has to design for the smallest set every client supports.
[2026-07-28](https://modelcontextprotocol.io/specification/2026-07-28) itself marks sampling as deprecated, a feature
too few clients offered.

The change is still the right one. MCP spread widely, but mostly in its simplest form. Broad but shallow adoption reads
as a sign that a protocol's complexity is too high. Lowering it is a valid answer. Nothing essential is lost either. A
server can still keep state, as the `basket_id` shows. It has to say so in its tools. It also carries the complexity
that comes with that, above all once it runs as several instances.

## What to check in your own setup

::: tip Four checks
Find out which version your clients speak. A client that opens with `initialize` still depends on sessions, so
everything in this post applies to it. Restart your server while such a client is connected and make another tool call.
If the call fails until you restart the client, your users will see the same after every update.

On the server side, answer an unknown or expired session ID with exactly 404. Only a 404 tells a client to start a new
session, as the claude.ai case shows. Use 400 only when the ID is missing and never answer with 500.

If you run a gateway, restart a server behind it and check that the next call through the gateway works. If you build on
the TypeScript or Python SDK client and still use sessions, handle the 404 in your own code, because neither client did
so in December 2026.

Moving to [2026-07-28](https://modelcontextprotocol.io/specification/2026-07-28) removes the problem, since there is no
session left to lose. Your servers do not have to wait for your clients. Behind a gateway that translates between the
versions, a server can move to [2026-07-28](https://modelcontextprotocol.io/specification/2026-07-28) before its clients
do. The team from the start of this post would then keep its issue-tracker tools through every update. :::