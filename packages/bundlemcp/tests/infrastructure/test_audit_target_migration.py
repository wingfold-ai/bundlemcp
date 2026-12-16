"""The migration that lets a management record name the user it acted on (OPS-18)."""

import importlib
import uuid

import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations

revision = importlib.import_module(
    "bundlemcp.infrastructure.postgres.migrations.versions.0021_audit_target_user"
)


def _run(conn: sa.Connection, step) -> None:
    with Operations.context(MigrationContext.configure(conn)):
        step()


def test_ops18_upgrade_adds_an_empty_target_and_downgrade_removes_it():
    """OPS-18: existing records get no target user; downgrade drops the column and index."""
    engine = sa.create_engine("sqlite://")
    with engine.begin() as conn:
        conn.execute(
            sa.text("CREATE TABLE audit_records (id CHAR(32) PRIMARY KEY, action VARCHAR)")
        )
        conn.execute(
            sa.text("INSERT INTO audit_records VALUES (:id, 'export.secrets_included')"),
            {"id": uuid.uuid4().hex},
        )

        _run(conn, revision.upgrade)
        assert conn.execute(sa.text("SELECT target_user_id FROM audit_records")).scalar() is None
        indexes = {i["name"] for i in sa.inspect(conn).get_indexes("audit_records")}
        assert "ix_audit_target_user_id" in indexes

        _run(conn, revision.downgrade)
        columns = {c["name"] for c in sa.inspect(conn).get_columns("audit_records")}
        assert columns == {"id", "action"}
