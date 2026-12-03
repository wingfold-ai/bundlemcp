---
title: "Handshake and stateless MCP behind one gateway"
description: MCP clients and servers now speak handshake and stateless versions of the protocol. A gateway between them mostly rewraps results, except when a server asks the user for input in the middle of a tool call.
summary: >-
  A gateway between handshake and stateless MCP mostly rewraps results. Only a stateless client in front of a
  handshake server that asks the user for input forces it to keep a tool call alive across two requests.
date: 2026-12-14
author: Marius Högger
draft: true
---
A user asks their assistant to book a meeting. The calendar tool starts the booking and then needs one more piece of
information: which calendar should hold the meeting? MCP has a feature for this called elicitation, available since
version [2025-06-18](https://modelcontextprotocol.io/specification/2025-06-18). During a
tool call the server sends the client an elicitation request with a short form. The client shows the form to the user
and returns the user's reply. A server may only do this with a client that has declared support for elicitation, either
once at the start of a session or, in the newer versions, in every request. While the user picks a calendar, the
half-finished booking has to be kept somewhere.

Where it is kept depends on the MCP version. Versions
[2025-03-26](https://modelcontextprotocol.io/specification/2025-03-26),
[2025-06-18](https://modelcontextprotocol.io/specification/2025-06-18) and
[2025-11-25](https://modelcontextprotocol.io/specification/2025-11-25) open every connection with an `initialize`
handshake. The server remembers what the handshake agreed as a session, under an ID it sends in the `Mcp-Session-Id`
header. This post calls them the <Badge type="warning" text="handshake" /> versions. In them the client sends the tool
call as an HTTP POST. The server can keep the response to that POST open as a stream of server-sent events and send its
`elicitation/create` request on it. The client posts the user's reply back. The server then finishes the call on the
same open stream, so the half-finished booking lives inside that open call.

Version [2026-07-28](https://modelcontextprotocol.io/specification/2026-07-28) changed this.
[Its changelog](https://modelcontextprotocol.io/specification/2026-07-28/changelog) sums the change up as "Make MCP
stateless", so this post calls [2026-07-28](https://modelcontextprotocol.io/specification/2026-07-28) and later versions
that keep its rules the <Badge type="info" text="stateless" /> versions. A stateless server keeps no tool call open
while it waits for the user. It ends the call at once with an `input_required` result. That result lists the elicitation
requests and usually carries a `requestState`, an opaque string in which the server records how far the call got. The
client shows the form. Then it sends the same tool call again with the user's reply and the unchanged `requestState`.
This post calls that second request the retry. Because the retry carries everything, any process of the server can
finish the call.

## Where the versions meet

Both kinds of versions offer the same tools, prompts and resources through the same methods, such as `tools/list` and
`tools/call`. [Why MCP dropped sessions](./why-mcp-dropped-sessions) explains why the handshake went away. In practice
the two meet because client support for the stateless versions is still rolling out, while servers such as GitHub's MCP
server have [spoken [2026-07-28](https://modelcontextprotocol.io/specification/2026-07-28) since July
2026](https://github.blog/changelog/2026-07-23-github-mcp-server-supports-the-next-mcp-specification/).

They meet most often in an MCP gateway. Like any gateway it sits in front of other services and handles what they share,
such as authentication and rate limits. An MCP gateway also bundles: it offers the tools of many MCP servers to a client
through one MCP endpoint, a single URL the client connects to. It authenticates the caller, meaning the person or API
key on whose behalf the client sends a request. Some gateways also meter calls, counting them per caller so that they
can charge for them. One bundle can hold handshake and stateless servers side by side, so the gateway has to answer
every client in the client's own version.

A gateway that carries real load usually runs as several instances behind a load balancer. If the load balancer sends
each request to any instance, without sticky routing that pins one client to one instance, then no instance may rely on
having seen the previous request. What the instances must share they keep in a shared store, a database outside the
gateway that every instance reaches. Under these conditions most of the translation rewraps results and error codes.
When a server asks the user something, the four combinations of client and server differ:

| Client | Server | What the gateway has to do |
| --- | --- | --- |
| <Badge type="warning" text="handshake" /> | <Badge type="warning" text="handshake" /> | Relay the elicitation request and the reply while the client's call stays open |
| <Badge type="warning" text="handshake" /> | <Badge type="info" text="stateless" /> | Turn `input_required` into an `elicitation/create` request and send the retry itself |
| <Badge type="info" text="stateless" /> | <Badge type="info" text="stateless" /> | Pass `input_required` and the retry through |
| <Badge type="info" text="stateless" /> | <Badge type="warning" text="handshake" /> | Bring the reply from the retry to the server's still open call, on whichever instance the retry lands |

Only the last combination forces the gateway to keep a waiting tool call alive across two separate client requests.

## Telling the versions apart

A gateway that serves both kinds on one URL has to decide for every request which kind it is answering. The request
itself carries the answer. A stateless request names its protocol version and the client's capabilities in a field of
its parameters called `_meta`. A handshake request instead is either an `initialize` request or carries the
`Mcp-Session-Id` header that the response to `initialize` handed out. Because the decision needs nothing but the
request, any instance can make it before it loads anything from the shared store.

Clients that speak both kinds follow a rule from the
[[2026-07-28](https://modelcontextprotocol.io/specification/2026-07-28) transport
spec](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/streamable-http). They may send their
first request in the stateless form. If the server answers with HTTP 400 and a body that is empty or holds none of the
errors the stateless versions define for themselves, such as `-32022` for an unsupported version, the client falls back
to `initialize`. A gateway that understands both forms has to refuse only a request in neither form, for example one
with no protocol version in `_meta` and no session ID. It should refuse it with HTTP 400 and a plain error that is not
one of those stateless errors, so that a client which spoke both kinds falls back to the handshake. A message such as
"supported: [2026-07-28](https://modelcontextprotocol.io/specification/2026-07-28),
[2025-11-25](https://modelcontextprotocol.io/specification/2025-11-25)" tells the operator, the person who runs the
gateway, why the request was refused when they read the log.

::: info How we do it in bundlemcp
We pick the path from the `protocolVersion` key in `_meta` alone, before any session is loaded. A request with neither
that key nor a session ID gets HTTP 400 with the generic JSON-RPC error `-32602` (invalid params), which is not one of
the stateless errors. A stateless request that names a version but lacks the capabilities gets the same code with a
shorter message.

```json
{"jsonrpc": "2.0", "id": null, "error": {"code": -32602,
  "message": "params._meta must carry io.modelcontextprotocol/protocolVersion and io.modelcontextprotocol/clientCapabilities, or the request must belong to a session opened with initialize; supported: 2026-07-28, 2025-11-25, 2025-06-18, 2025-03-26",
  "data": {"supported": ["2026-07-28", "2025-11-25", "2025-06-18", "2025-03-26"]}}}
```

:::

## Same tools, different wrapping

The results of the two kinds carry the same content in a different wrapping. A stateless result always names its
`resultType`: `complete` for a finished result, `input_required` for one that asks the user something. Results that a
client may keep for a while carry two more fields. The tool list, the result of `tools/list`, is the common example. Its
`ttlMs` says how many milliseconds the client may reuse it before asking again. Its `cacheScope` says who may reuse it.

`cacheScope: public` means the list is the same for every caller, so a cache may hand it to anyone who asks the same
server. A hosted assistant that serves thousands of users through one connection is such a cache. `private` means the
list belongs to the caller who received it. Suppose a server shows an `export_payroll` tool only to accountants. Its
list must then be `private`, or the hosted assistant could show that tool to every other user after one accountant asked
for the list. Handshake clients know none of these fields. They learn about a changed tool list from a change notice
instead, which the next section covers.

Error codes moved as well. A request for a resource that does not exist gets error `-32002` in the handshake versions
and `-32602` in the stateless ones, as the changelog notes. A gateway can keep all of these differences in one
translation layer per kind of version. The code that lists tools or reads a resource then works the same for every
client, so a fix to it reaches handshake and stateless clients at once.

::: info How we do it in bundlemcp
Our tool lists come from the bundle. Every caller of an endpoint gets the same tools with the same names and
descriptions, so we mark the list `public` and let clients reuse it for five minutes. Nothing about the caller is in it.
Calling a tool still needs the caller's own credentials on every request. One case differs. A user who still has to
connect their own account to a server sees an extra `<server>__connect_account` tool for it. That list belongs to this
user alone, so we mark it `private`. For a missing resource we answer ourselves, with the code of the client's version.
:::

## Change notices

A change notice tells a client that a server's tools, prompts or resources changed, so that it reads the list again. A
handshake client receives notices on a separate HTTP GET request to the server, which can stay open for the whole
session. A stateless client sends one long-lived `subscriptions/listen` request and names the notices it wants. That
does not contradict the name stateless. The listen request is a single request that any server process can answer,
with no session behind it. A gateway listens to each server it bundles in the server's own way. It then has to pass
each notice on to every client whose bundle contains that server.

Several instances make this harder. A client's open stream lives on exactly one instance, the one that received the
request that opened it. The change, however, may be heard by any other instance. The instances therefore need a message
bus, a channel in the shared store on which one instance publishes a message and every instance receives it. Each
instance then checks which of the streams it holds belong to the affected bundles and sends the notice there.

A broken stream adds a second problem. In the handshake versions a server could attach an event ID to every message
on a stream. A client that lost the stream reconnected with the header `Last-Event-ID`. The server could then send the
missed messages again. The stateless versions removed this. A notice sent while the gateway's stream to a server was
down is simply lost. The only safe reaction is to assume that everything changed while the stream was down: read every
watched list again after reconnecting and tell the clients that it changed.

::: info How we do it in bundlemcp
Every instance keeps a list of the client streams it holds. When an instance hears that a server's tools changed, it
reads that server's tools again. It then publishes a message on the message bus for each bundle containing the server,
saying that the bundle's lists changed. A short lock in the shared store makes sure only one instance does the reading,
even if several heard the same notice. Every instance then sends `notifications/tools/list_changed` to the streams it
holds for those bundles. After we reopen a broken stream to a stateless server, we treat every list we watch on it as
changed and go through the same steps. That costs one extra read per list and closes the gap.
:::

## Elicitation in three of the four combinations

A <Badge type="warning" text="handshake" /> client in front of a <Badge type="warning" text="handshake" /> server is
plain relaying. The client's tool call stays open on the instance that received it, which also holds the call to the
server. The gateway passes the server's `elicitation/create` request on to the client. The user's reply comes back as a
new POST. It may reach a different instance. That instance forwards the reply over the message bus to the instance
holding the call. The final result then goes back on the client's original call, which is still open.

A <Badge type="warning" text="handshake" /> client in front of a <Badge type="info" text="stateless" /> server needs a
translation. The server ends the call with `input_required`. The gateway, acting as the client of that server, takes
each elicitation request out of the result and sends it to the handshake client as an `elicitation/create` request. When
the user's reply comes back, the gateway itself sends the retry to the server with the reply and the server's
`requestState`. The handshake client sees an ordinary open tool call.

A <Badge type="info" text="stateless" /> client in front of a <Badge type="info" text="stateless" /> server needs no
waiting either. The gateway passes the `input_required` result to the client and the retry back to the server. It still
has a reason to add something. The server knows nothing about the gateway's caller, so it cannot stop one user from
sending a retry with another user's `requestState`. A gateway that meters calls also wants to know that a retry belongs
to a call it already counted. It can wrap the server's `requestState` inside one of its own that records these facts.
The spec requires a server to protect a `requestState` against changes by the client, for example with a signature,
whenever the state affects authorization or business logic. The gateway's wrapper does both, so it needs that protection
too.

::: info How we do it in bundlemcp
For a handshake client we send the elicitation request on the client's GET stream, through the message bus to whichever
instance holds that stream. The spec prefers the response stream of the tool call itself for requests that belong to a
call. Our choice means a client without an open GET stream cannot receive the request. The call then fails with an
error. For a stateless server we rely on the MCP SDK we build on. When a tool call returns `input_required`, the SDK
passes each elicitation request to the same handler that receives `elicitation/create` from a handshake server. It then
sends the retry with the replies by itself, for up to ten rounds, since one call may ask the user more than once.

Between two stateless sides we encrypt our own `requestState`, with the server's inside it, under a key that all our
instances share. It names the caller, the tool, a digest of the arguments, the key under which we meter the call and an
expiry, 30 minutes by default. A changed `requestState` fails to decrypt. A retry by another user or with
other arguments does not match. The metering key makes sure a call that asks the user several times is charged once.
:::

## A stateless client in front of a handshake server

The fourth combination, a <Badge type="info" text="stateless" /> client in front of
a <Badge type="warning" text="handshake" /> server, is the one where the gateway has to wait. The handshake server sends
`elicitation/create` and keeps its tool call open, which means the gateway holds an open HTTP connection to the server.
The stateless client expects the opposite: an immediate `input_required` result, which ends its request. Its retry is a
new request, so the load balancer may hand it to any instance. The instance that holds the open connection to the server
is called the holding instance below. The one that gets the retry is the receiving instance. Unlike in the first
combination, no client request stays open on the holding instance to carry the final result back.

Any approach has to bring the user's reply from the receiving instance to the server's open call, or else replace that
call. Three approaches do this. Sticky routing sends the retry straight to the holding instance. The load balancer then
needs to know which instance that is. The only trace of it in the retry is the `requestState` inside the JSON body,
which load balancers do not read. The spec also gives the client no routing hint to send back. The call is also lost
whenever the holding instance stops, after a crash, a deploy or a scale-down, because the open connection to the server
ends with that instance.

The second approach is called parking here. The holding instance keeps the server's call open and answers the client
with `input_required`. The receiving instance sends the user's reply over the message bus to the holding instance, which
passes it to the server and sends the final result back the same way. Parking needs no help from the load balancer, but
it still loses the call when the holding instance stops. The third approach is re-running. The receiving instance starts
the tool call again from the beginning on a new session of its own with the server, opened with `initialize`. It answers
the server's elicitation requests from the replies that the retry carries. This works on any instance, but the tool
repeats whatever it did before it asked. A calendar tool that reserved a time slot before asking for the calendar would
reserve a second slot.

::: info How we do it in bundlemcp
We park. We fall back to re-running when parking cannot work. The holding instance answers the client with
`input_required` and a `requestState` that names the waiting call. The receiving instance publishes the user's reply on
the message bus under that name. A live holding instance normally picks it up within milliseconds, so we wait two
seconds for it. It then passes the reply to the server and streams the final result back over the bus to the receiving
instance, which returns it to the client.

<LikeC4Diagram
  view="versionPark"
  caption="Parking a tool call: the holding instance keeps the server's call open and answers the client with
    input_required (1 to 4). The retry reaches the receiving instance (5), and the reply and the result
    travel between the two instances over the message bus (6 to 10)."
/>

If no instance picks the reply up, for example because the holding instance shut down during a deploy, the receiving
instance re-runs the call and logs the re-run. The client still gets a result. The re-run matches each elicitation
request to a reply of the same kind from the retry. A call that asked the user several times can therefore fail on a
re-run, because the retry carries only the latest replies. We park first because re-running on every elicitation would
repeat the tool's work every single time.
:::

## Talking to each server in its own version

A gateway is a client too, towards every server it bundles. Each of those servers may speak a different version. The
gateway can try the stateless form first, with the `server/discover` request, which every stateless server must answer
with its versions and capabilities. If the server knows only the handshake, the gateway falls back to `initialize`. It
then remembers the result for that server. Towards a handshake server the gateway holds a session of its own. If any
instance may serve the client's next request, the server's session ID has to be in the shared store too. Otherwise the
next instance would open a second session at the server, which knows nothing of what the first session set up. A
stateless client has no session to tie the server's session to, so each instance can use a server session of its own for
it.

:::: info How we do it in bundlemcp
The operator decides how each server is reached through its `protocol_mode` setting in the management API. `auto`
negotiates as described. `session` always uses the handshake versions. A date such as `2026-07-28` pins that version.
When a handshake client calls a handshake server, we store the server's session ID in the client's session record in the
shared store, so any instance continues that session without a new handshake. For a stateless client each instance uses
a server session from its own pool.

The local Docker Compose stack from our [quickstart](https://github.com/wingfold-ai/bundlemcp#quickstart) registers an
`echo` server that speaks [2026-07-28](https://modelcontextprotocol.io/specification/2026-07-28). A handshake client can
still use it. It opens a session (the authorization and accept headers are left out here):
```http
POST /demo/mcp
Content-Type: application/json

{"jsonrpc": "2.0", "id": 1, "method": "initialize",
 "params": {"protocolVersion": "2025-11-25", "capabilities": {}, "clientInfo": {"name": "demo", "version": "0"}}}

HTTP/1.1 200 OK
mcp-session-id: zYOyrYQMZYhrNdqdiIEFrlo9ziktxkqv
```

Then it calls the stateless server's `reverse` tool on that session and gets the result as plain JSON:

```http
POST /demo/mcp
Mcp-Session-Id: zYOyrYQMZYhrNdqdiIEFrlo9ziktxkqv

{"jsonrpc": "2.0", "id": 2, "method": "tools/call",
 "params": {"name": "echo__reverse", "arguments": {"text": "sessions"}}}

HTTP/1.1 200 OK
Content-Type: application/json

{"jsonrpc": "2.0", "id": 2, "result": {"content": [{"type": "text", "text": "snoisses"}], ...}}
```

The tool is called `echo__reverse` because we prefix each tool with its server's name, so that tools from different
servers in one bundle cannot clash.

::: details The full commands, ready to run
```sh
# Start the stack (repo root) and use its dev key
docker compose -f deploy/docker-compose.yml up -d --wait
KEY=bmcp_sk_devservicekey000000000000000000000000

# The version the gateway negotiated with the echo server
curl -s http://localhost:8000/api/v1/upstreams/echo -H "Authorization: Bearer $KEY" \
  | grep -o '"protocol_version":"[^"]*"'

# A handshake client opens a session with 2025-11-25 and keeps the session ID
SID=$(curl -si http://localhost:8000/demo/mcp \
  -H "Authorization: Bearer $KEY" -H 'Content-Type: application/json' \
  -H 'Accept: application/json, text/event-stream' \
  -d '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-11-25","capabilities":{},"clientInfo":{"name":"demo","version":"0"}}}' \
  | awk 'tolower($1)=="mcp-session-id:" {print $2}' | tr -d '\r')

# On that session it calls a tool of the stateless echo server
curl -s http://localhost:8000/demo/mcp -H "Authorization: Bearer $KEY" -H "Mcp-Session-Id: $SID" \
  -H 'MCP-Protocol-Version: 2025-11-25' -H 'Content-Type: application/json' \
  -H 'Accept: application/json, text/event-stream' \
  -d '{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"echo__reverse","arguments":{"text":"sessions"}}}'

# A request in neither form is turned away
curl -si http://localhost:8000/demo/mcp -H "Authorization: Bearer $KEY" \
  -H 'Content-Type: application/json' -H 'Accept: application/json, text/event-stream' \
  -d '{"jsonrpc":"2.0","id":3,"method":"tools/list","params":{}}'
```

The first command prints `"protocol_version":"2026-07-28"`. The tool call answers `snoisses`. The last request gets
HTTP 400 with error `-32602`.
:::

::::

## Cancelling a call

Users stop tool calls. Someone asks for a report export that takes two minutes, then presses the stop button after ten
seconds. The client has to tell the server, or the server keeps working on an export nobody will read. In the handshake
versions the client sends a `notifications/cancelled` message that names the call. The spec said a dropped connection
should not be taken as cancelling. The stateless versions turned this around. A stateless client cancels a call by
closing the response on which the server answers it. The server must treat that as a cancellation.

A server notices a closed response most reliably while it streams. A gateway that answers stateless clients can
therefore stream every tool call as server-sent events, even a fast one. Each call then has a response stream that the
client can close. The gateway can watch that stream. The cost is one extra line of framing per result.

::: info How we do it in bundlemcp
Every `tools/call` from a stateless client gets a stream, even when the result is ready at once:

```http
HTTP/1.1 200 OK
Content-Type: text/event-stream; charset=utf-8

data: {"jsonrpc": "2.0", "id": 3, "result": {"content": [{"type": "text", "text": "snoisses"}], ...}}
```

While the call runs, we check four times a second whether the client is still there. If it has gone, we end the call to
the server and record it as cancelled for metering. When a handshake client sends `notifications/cancelled` instead, the
instance that receives it publishes the cancellation on the message bus. The instance running the call then ends it. We
also end a handshake client's call when its connection drops, although the handshake versions do not require that.
:::

## For your own server

A server author can spare every gateway the waiting described above for a stateless client in front of a handshake
server. If the server speaks a stateless version, returns `input_required` for every elicitation and puts all it needs
to continue into the `requestState`, then any process of the server can complete the call from the retry. A gateway in
front of it never has to hold an open connection. If the `requestState` affects who may do what, the server has to
protect it against changes by the client, for example with an HMAC signature or authenticated encryption, because the
client carries it back.

Handshake servers that ask the user something may meet gateways that re-run a call when the instance holding it goes
away. Such a server stays safe if each tool asks for everything it needs before it changes anything. A calendar tool
that asks for the calendar first and reserves the slot afterwards can be re-run without booking the meeting twice.
