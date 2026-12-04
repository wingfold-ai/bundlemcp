from mcp.shared.exceptions import MCPError


def jsonrpc_error(exc: BaseException) -> MCPError | None:
    """The JSON-RPC error anywhere in ``exc``'s chain or groups, if there is one."""
    pending: list[BaseException] = [exc]
    seen: set[int] = set()
    while pending:
        current = pending.pop()
        if id(current) in seen:
            continue
        seen.add(id(current))
        if isinstance(current, MCPError):
            return current
        if isinstance(current, BaseExceptionGroup):
            pending.extend(current.exceptions)
        for linked in (current.__cause__, current.__context__):
            if linked is not None:
                pending.append(linked)
    return None


def jsonrpc_code(exc: BaseException) -> int | None:
    """The code of the JSON-RPC error anywhere in ``exc``'s chain or groups, if there is one."""
    error = jsonrpc_error(exc)
    return error.code if error is not None else None
