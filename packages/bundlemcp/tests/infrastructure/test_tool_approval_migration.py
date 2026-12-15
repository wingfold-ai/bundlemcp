"""The migration that adds a server's approval policy and a tool's deactivation (UPS-46, UPS-48)."""

import importlib
import uuid

import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations

revision = importlib.import_module(
    "bundlemcp.infrastructure.postgres.migrations.versions.0020_tool_approval_and_deactivation"
)


def _run(conn: sa.Connection, step) -> None:
    with Operations.context(MigrationContext.configure(conn)):
        step()


def test_ups46_ups48_upgrade_leaves_every_server_inheriting_and_every_tool_active():
    """UPS-46/UPS-48: existing servers inherit the default policy and existing tools stay
    active; downgrade removes both columns."""
    engine = sa.create_engine("sqlite://")
    with engine.begin() as conn:
        conn.execute(sa.text("CREATE TABLE mcp_servers (id CHAR(32) PRIMARY KEY, name VARCHAR)"))
        conn.execute(sa.text("CREATE TABLE tools (id CHAR(32) PRIMARY KEY, name VARCHAR)"))
        conn.execute(
            sa.text("INSERT INTO mcp_servers VALUES (:id, 'notes')"), {"id": uuid.uuid4().hex}
        )
        conn.execute(sa.text("INSERT INTO tools VALUES (:id, 'search')"), {"id": uuid.uuid4().hex})

        _run(conn, revision.upgrade)

        assert (
            conn.execute(sa.text("SELECT tool_approval_policy FROM mcp_servers")).scalar() is None
        )
        assert conn.execute(sa.text("SELECT deactivated_at FROM tools")).scalar() is None

        _run(conn, revision.downgrade)
        assert {c["name"] for c in sa.inspect(conn).get_columns("mcp_servers")} == {"id", "name"}
        assert {c["name"] for c in sa.inspect(conn).get_columns("tools")} == {"id", "name"}
