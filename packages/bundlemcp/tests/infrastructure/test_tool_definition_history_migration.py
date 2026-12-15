"""The migration that starts every cached tool's history (UPS-43, UPS-45, UPS-18)."""

import importlib
import json
import uuid

import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations

revision = importlib.import_module(
    "bundlemcp.infrastructure.postgres.migrations.versions.0019_tool_definition_history"
)


def _run(conn: sa.Connection, step) -> None:
    with Operations.context(MigrationContext.configure(conn)):
        step()


def test_ups43_upgrade_gives_every_tool_an_acknowledged_version_one():
    """UPS-43/UPS-45/UPS-18: each existing tool gets version 1 from its current definition,
    starts acknowledged and unchanged, and is marked as not having its output schema
    captured; downgrade removes the table and every new column."""
    engine = sa.create_engine("sqlite://")
    tool_id = uuid.uuid4()
    with engine.begin() as conn:
        conn.execute(
            sa.text(
                "CREATE TABLE tools (id CHAR(32) PRIMARY KEY, title VARCHAR, description VARCHAR, "
                "input_schema JSON, annotations JSON, schema_hash VARCHAR NOT NULL)"
            )
        )
        conn.execute(sa.text("CREATE TABLE audit_records (id CHAR(32) PRIMARY KEY)"))
        conn.execute(
            sa.text("INSERT INTO tools VALUES (:id, NULL, 'Search', :schema, NULL, 'h1')"),
            {"id": tool_id.hex, "schema": json.dumps({"type": "object"})},
        )

        _run(conn, revision.upgrade)

        tool = conn.execute(
            sa.text(
                "SELECT version, acknowledged_version, changed_since, pending_changes, "
                "output_schema_captured FROM tools"
            )
        ).one()
        assert tuple(tool) == (1, 1, None, "[]", 0)
        version = conn.execute(
            sa.text("SELECT tool_id, version, description, schema_hash, changes FROM tool_versions")
        ).one()
        assert tuple(version) == (tool_id.hex, 1, "Search", "h1", "[]")
        conn.execute(sa.text("INSERT INTO audit_records (id, tool_version) VALUES ('x', 2)"))

        _run(conn, revision.downgrade)
        tables = set(sa.inspect(conn).get_table_names())
        assert "tool_versions" not in tables
        columns = {c["name"] for c in sa.inspect(conn).get_columns("tools")}
        assert columns == {
            "id",
            "title",
            "description",
            "input_schema",
            "annotations",
            "schema_hash",
        }
        audit = {c["name"] for c in sa.inspect(conn).get_columns("audit_records")}
        assert audit == {"id"}
