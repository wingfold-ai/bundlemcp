from bundlemcp.api.mcp.upstream.jsonrpc_code import jsonrpc_error

UPSTREAM_FAILED = "the upstream server failed to answer"


def client_error_message(exc: BaseException, limit: int = 500) -> str:
    """What a client is told about a failed upstream request.

    A JSON-RPC error the upstream answered with is its own message to the caller
    and is passed on. Any other exception (a refused connection, a timeout, a
    fault in the gateway) can carry internal hosts, URLs or paths, so the client
    gets a fixed message and the detail stays in the operator's records.
    """
    error = jsonrpc_error(exc)
    if error is not None:
        return error.error.message[:limit]
    return UPSTREAM_FAILED
