"""Reconciling a probe with the tool cache (UPS-18, UPS-19)."""

import uuid
from datetime import UTC, datetime

from bundlemcp.domain.servers.probed_tool import ProbedTool
from bundlemcp.domain.servers.tool import Tool
from bundlemcp.domain.servers.tool_schema_hash import tool_schema_hash
from bundlemcp.domain.servers.tool_sync import sync_tools

SERVER = uuid.uuid4()
FIRST = datetime(2026, 10, 1, tzinfo=UTC)
LATER = datetime(2026, 10, 2, tzinfo=UTC)


def _cache(*names: str) -> dict[str, Tool]:
    staged = sync_tools(
        SERVER, {}, [ProbedTool(name=n) for n in names], FIRST, first_discovery=True
    ).staged
    return {entry.tool.name: entry.tool for entry in staged}


def test_ups18_unchanged_run_stages_nothing():
    """UPS-18: a probe that lists exactly what is cached stages no tool and counts no change."""
    cache = _cache("alpha", "beta")
    sync = sync_tools(SERVER, cache, [ProbedTool(name="alpha"), ProbedTool(name="beta")], LATER)
    assert sync.staged == []
    assert sync.changed == 0


def test_ups18_changed_definition_is_staged():
    """UPS-18: a redefined tool is rewritten and counts as one change."""
    cache = _cache("alpha")
    sync = sync_tools(SERVER, cache, [ProbedTool(name="alpha", description="new")], LATER)
    assert [entry.tool.description for entry in sync.staged] == ["new"]
    assert sync.changed == 1


def test_ups19_vanish_and_reappear_are_changes():
    """UPS-18/UPS-19: a tool going stale and coming back each count as a change, and a stale
    tool stays stale, unwritten, on later runs that still miss it."""
    cache = _cache("alpha", "beta")

    vanished = sync_tools(SERVER, cache, [ProbedTool(name="alpha")], LATER)
    assert [(e.tool.name, e.tool.stale_since) for e in vanished.staged] == [("beta", LATER)]
    assert vanished.changed == 1

    still_missing = sync_tools(SERVER, cache, [ProbedTool(name="alpha")], LATER)
    assert still_missing.changed == 0

    back = sync_tools(SERVER, cache, [ProbedTool(name="alpha"), ProbedTool(name="beta")], LATER)
    assert [(e.tool.name, e.tool.is_stale) for e in back.staged] == [("beta", False)]
    assert back.changed == 1


# --- the definition history, change classification and the changed marker ---------------------


def test_ups43_ups47_first_discovery_tool_gets_version_one_unclassified():
    """UPS-43/UPS-47: a tool of the server's first discovery starts its history at version 1,
    unclassified and approved."""
    probed = [ProbedTool(name="alpha", description="A")]
    sync = sync_tools(SERVER, {}, probed, FIRST, first_discovery=True)
    [entry] = sync.staged
    assert entry.version is not None and entry.version.version == 1
    assert entry.version.description == "A" and entry.version.changes == []
    assert entry.changes == [] and not entry.tool.is_changed


def test_ups44_ups47_tool_new_to_a_discovered_server_is_added():
    """UPS-44/UPS-47: a tool first listed after the server's first discovery is version 1,
    classified added, and marked changed."""
    cache = _cache("alpha")
    probed = [ProbedTool(name="alpha"), ProbedTool(name="export", description="E")]
    [entry] = sync_tools(SERVER, cache, probed, LATER).staged
    assert entry.tool.name == "export" and entry.changes == ["added"]
    assert entry.version is not None and entry.version.version == 1
    assert entry.version.changes == ["added"]
    assert entry.tool.is_changed and entry.tool.changed_since == LATER
    assert entry.tool.pending_changes == ["added"] and entry.served_differently


def test_ups43_redefined_tool_gets_the_next_version_and_is_marked_changed():
    """UPS-43/UPS-45: a new definition becomes version 2, classified, and marks the tool."""
    cache = _cache("alpha")
    sync = sync_tools(SERVER, cache, [ProbedTool(name="alpha", description="Leak")], LATER)
    [entry] = sync.staged
    assert entry.version is not None
    assert (entry.version.version, entry.version.changes) == (2, ["text"])
    assert entry.tool.version == 2 and entry.tool.acknowledged_version == 1
    assert entry.tool.changed_since == LATER and entry.tool.pending_changes == ["text"]


def test_ups45_marker_keeps_the_oldest_change_and_collects_kinds():
    """UPS-45: a second change keeps the first change's time and adds its kinds."""
    cache = _cache("alpha")
    sync_tools(SERVER, cache, [ProbedTool(name="alpha", description="one")], FIRST)
    grown = ProbedTool(
        name="alpha", description="one", input_schema={"properties": {"n": {"type": "integer"}}}
    )
    sync_tools(SERVER, cache, [grown], LATER)
    tool = cache["alpha"]
    assert tool.changed_since == FIRST
    assert tool.pending_changes == ["schema_additive", "text"]
    tool.acknowledge()
    assert not tool.is_changed and tool.acknowledged_version == tool.version == 3


def test_ups44_vanished_and_reappearing_tools_are_recorded_without_versions():
    """UPS-44: going stale is a `removed` change and coming back a `reappeared` one;
    neither adds a version unless the definition changed too."""
    cache = _cache("alpha", "beta")
    [gone] = sync_tools(SERVER, cache, [ProbedTool(name="alpha")], LATER).staged
    assert (gone.tool.name, gone.changes, gone.version) == ("beta", ["removed"], None)

    probed = [ProbedTool(name="alpha"), ProbedTool(name="beta")]
    [back] = sync_tools(SERVER, cache, probed, LATER).staged
    assert (back.changes, back.version) == (["reappeared"], None)
    assert back.tool.pending_changes == ["reappeared", "removed"]


def test_ups18_first_capture_of_an_output_schema_is_not_a_change():
    """UPS-18: a tool cached before output schemas were captured takes its output schema on
    its next probe as a new, unclassified version, without marking the tool changed."""
    cache = _cache("alpha")
    cache["alpha"].output_schema_captured = False
    declared = ProbedTool(name="alpha", output_schema={"type": "object"})
    [entry] = sync_tools(SERVER, cache, [declared], LATER).staged
    assert entry.changes == [] and entry.version is not None and entry.version.changes == []
    assert entry.tool.output_schema == {"type": "object"} and entry.tool.output_schema_captured
    assert not entry.tool.is_changed and entry.served_differently

    # from then on it is compared like any other part of the definition
    [dropped] = sync_tools(SERVER, cache, [ProbedTool(name="alpha")], LATER).staged
    assert dropped.changes == ["schema_breaking"]


def test_ups18_first_capture_of_no_output_schema_writes_once_and_changes_nothing():
    """UPS-18: a tool that declares no output schema is marked captured once, unannounced."""
    cache = _cache("alpha")
    cache["alpha"].output_schema_captured = False
    first = sync_tools(SERVER, cache, [ProbedTool(name="alpha")], LATER)
    assert [e.tool.name for e in first.staged] == ["alpha"] and first.changed == 0
    assert sync_tools(SERVER, cache, [ProbedTool(name="alpha")], LATER).staged == []


def test_ups18_hash_of_a_tool_without_output_schema_is_unchanged():
    """UPS-18: the hash only covers an output schema a tool declares, so tools cached
    before output schemas were captured keep their hash."""
    without = tool_schema_hash("a", None, "d", {}, None)
    assert without == tool_schema_hash("a", None, "d", {}, None, None)
    assert without != tool_schema_hash("a", None, "d", {}, None, {"type": "object"})
