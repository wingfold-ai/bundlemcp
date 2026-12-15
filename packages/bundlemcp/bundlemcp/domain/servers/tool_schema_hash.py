"""Change detection for cached upstream tool definitions."""

import hashlib
import json
from typing import Any


def tool_schema_hash(
    name: str,
    title: str | None,
    description: str | None,
    input_schema: dict,
    annotations: dict | None,
    output_schema: dict | None = None,
) -> str:
    """Stable hash over the full definition; only changed hashes hit Postgres.

    The output schema joins the hashed document only when the tool declares one, so a tool
    without one keeps the hash it had before output schemas were captured.
    """
    document: dict[str, Any] = {
        "name": name,
        "title": title,
        "description": description,
        "input_schema": input_schema,
        "annotations": annotations,
    }
    if output_schema is not None:
        document["output_schema"] = output_schema
    canonical = json.dumps(document, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()
