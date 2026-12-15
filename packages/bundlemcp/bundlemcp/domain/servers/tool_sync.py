"""Reconciling what a probe saw with what is cached, writing only what changed."""

import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from bundlemcp.domain.servers.probed_tool import ProbedTool
from bundlemcp.domain.servers.tool import Tool
from bundlemcp.domain.servers.tool_change_classifier import classify_tool_change
from bundlemcp.domain.servers.tool_change_kind import ToolChangeKind
from bundlemcp.domain.servers.tool_definition import ToolDefinition
from bundlemcp.domain.servers.tool_schema_hash import tool_schema_hash
from bundlemcp.domain.servers.tool_version import ToolVersion


class StagedTool(BaseModel):
    """One cached tool a probe changed, and what it changed."""

    tool: Tool = Field(description="The cached tool as it is to be written")
    changes: list[ToolChangeKind] = Field(
        default_factory=list,
        description="The kinds of change an admin is told about; empty for a tool of the "
        "server's first discovery and for a first capture of an output schema",
    )
    version: ToolVersion | None = Field(
        default=None,
        description="The definition to add to the tool's history, when it has a new one",
    )
    served_differently: bool = Field(
        description="Whether clients listing the tool now see something else"
    )


class ToolSync(BaseModel):
    """What one successful probe changes in a server's cached tools."""

    staged: list[StagedTool] = Field(
        default_factory=list,
        description="Tools to write: new, redefined, vanished, reappeared, or whose output "
        "schema was captured for the first time. Empty when the probe saw exactly what is cached",
    )

    @property
    def changed(self) -> int:
        """How many tools changed what clients see; each one changes the tool set."""
        return sum(1 for staged in self.staged if staged.served_differently)


def _hash(seen: ProbedTool, *, with_output: bool = True) -> str:
    return tool_schema_hash(
        seen.name,
        seen.title,
        seen.description,
        seen.input_schema,
        seen.annotations,
        seen.output_schema if with_output else None,
    )


def _redefine(
    row: Tool, seen: ProbedTool, digest: str, changes: set[ToolChangeKind], now: datetime
) -> ToolVersion:
    row.title = seen.title
    row.description = seen.description
    row.input_schema = seen.input_schema
    row.output_schema = seen.output_schema
    row.annotations = seen.annotations
    row.schema_hash = digest
    row.output_schema_captured = True
    row.version += 1
    return ToolVersion(
        tool_id=row.id,
        version=row.version,
        title=row.title,
        description=row.description,
        input_schema=row.input_schema,
        output_schema=row.output_schema,
        annotations=row.annotations,
        schema_hash=digest,
        changes=sorted(changes - {ToolChangeKind.REAPPEARED}),
        first_seen_at=now,
    )


def _first_version(tool: Tool, now: datetime, changes: list[ToolChangeKind]) -> ToolVersion:
    return ToolVersion(
        tool_id=tool.id,
        version=1,
        title=tool.title,
        description=tool.description,
        input_schema=tool.input_schema,
        output_schema=tool.output_schema,
        annotations=tool.annotations,
        schema_hash=tool.schema_hash,
        changes=changes,
        first_seen_at=now,
    )


def sync_tools(
    server_id: uuid.UUID,
    existing: dict[str, Tool],
    probed: list[ProbedTool],
    now: datetime,
    *,
    first_discovery: bool = False,
) -> ToolSync:
    """Bring the cached tools in line with a successful probe.

    A tool is staged only when it is new, its definition hash moved, the probe
    no longer lists it (it goes stale) or the probe lists it again (it stops
    being stale). A probe that saw exactly what is cached stages nothing. A
    vanished tool is never deleted here: it keeps its curation and is served
    again with it if it comes back.

    Every new definition becomes a version of the tool's history, and every change is
    classified and marks the tool changed until an admin acknowledges it. A tool seen for
    the first time is a change of kind ``added``, except on the server's first discovery,
    whose tools start acknowledged: registering the server is their review. A tool cached
    before output schemas were captured takes its output schema, or the fact that it has
    none, on its next probe without that counting as a change.
    """
    sync = ToolSync()
    for seen in probed:
        digest = _hash(seen)
        row = existing.get(seen.name)
        if row is None:
            tool = Tool(
                server_id=server_id,
                name=seen.name,
                title=seen.title,
                description=seen.description,
                input_schema=seen.input_schema,
                output_schema=seen.output_schema,
                annotations=seen.annotations,
                schema_hash=digest,
            )
            added = [] if first_discovery else [ToolChangeKind.ADDED]
            if added:
                tool.note_change(set(added), now)
            sync.staged.append(
                StagedTool(
                    tool=tool,
                    changes=added,
                    version=_first_version(tool, now, added),
                    served_differently=True,
                )
            )
            continue
        changes: set[ToolChangeKind] = {ToolChangeKind.REAPPEARED} if row.is_stale else set()
        row.stale_since = None
        if row.schema_hash == digest:
            if not changes and row.output_schema_captured:
                continue
            row.output_schema_captured = True
            if changes:
                row.note_change(changes, now)
            sync.staged.append(
                StagedTool(tool=row, changes=sorted(changes), served_differently=bool(changes))
            )
            continue
        first_capture = not row.output_schema_captured
        if first_capture and row.schema_hash == _hash(seen, with_output=False):
            # only the output schema is new, and it was never captured before
            version = _redefine(row, seen, digest, changes, now)
            if changes:
                row.note_change(changes, now)
            sync.staged.append(
                StagedTool(
                    tool=row, changes=sorted(changes), version=version, served_differently=True
                )
            )
            continue
        changes |= classify_tool_change(
            ToolDefinition.of(row), ToolDefinition.of(seen), compare_output=not first_capture
        )
        version = _redefine(row, seen, digest, changes, now)
        if changes:
            row.note_change(changes, now)
        sync.staged.append(
            StagedTool(tool=row, changes=sorted(changes), version=version, served_differently=True)
        )
    listed = {seen.name for seen in probed}
    for name, row in existing.items():
        if name not in listed and not row.is_stale:
            row.stale_since = now
            row.note_change({ToolChangeKind.REMOVED}, now)
            sync.staged.append(
                StagedTool(tool=row, changes=[ToolChangeKind.REMOVED], served_differently=True)
            )
    return sync
