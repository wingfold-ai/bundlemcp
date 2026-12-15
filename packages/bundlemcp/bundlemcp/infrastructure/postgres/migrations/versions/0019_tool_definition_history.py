"""Keep every definition a tool has had, and whether its changes were acknowledged.

Expand-only. ``tools`` gains the output schema, which discovery did not keep before, the
number of its current definition, the version an admin last acknowledged, and the
unacknowledged change state. ``tool_versions`` holds the history; every existing tool gets
version 1, its current definition, acknowledged. Existing tools are marked as not having
their output schema captured, so the first discovery after the upgrade records it without
reporting a change. Audit records gain the tool version a tool-change record is about. The
previous release ignores every new column and the new table.

Downgrade drops the table and the columns, and with them every tool's history and its
acknowledgement state.
"""

import uuid
from collections.abc import Sequence
from datetime import UTC, datetime

import sqlalchemy as sa
from alembic import op

revision: str = "0019"
down_revision: str | None = "0018"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_TOOL_COLUMNS = (
    "output_schema",
    "output_schema_captured",
    "version",
    "acknowledged_version",
    "changed_since",
    "pending_changes",
)


def upgrade() -> None:
    with op.batch_alter_table("tools") as batch:
        batch.add_column(sa.Column("output_schema", sa.JSON(), nullable=True))
        # true for tools discovered from now on; existing ones are set false below
        batch.add_column(
            sa.Column(
                "output_schema_captured", sa.Boolean(), nullable=False, server_default=sa.true()
            )
        )
        batch.add_column(
            sa.Column("version", sa.Integer(), nullable=False, server_default=sa.text("1"))
        )
        batch.add_column(
            sa.Column(
                "acknowledged_version", sa.Integer(), nullable=False, server_default=sa.text("1")
            )
        )
        batch.add_column(sa.Column("changed_since", sa.DateTime(timezone=True), nullable=True))
        batch.add_column(
            sa.Column("pending_changes", sa.JSON(), nullable=False, server_default=sa.text("'[]'"))
        )
    op.execute(sa.text("UPDATE tools SET output_schema_captured = false"))

    versions = op.create_table(
        "tool_versions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("tool_id", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(), nullable=True),
        sa.Column("description", sa.String(), nullable=True),
        sa.Column("input_schema", sa.JSON(), nullable=True),
        sa.Column("output_schema", sa.JSON(), nullable=True),
        sa.Column("annotations", sa.JSON(), nullable=True),
        sa.Column("schema_hash", sa.String(), nullable=False),
        sa.Column("changes", sa.JSON(), nullable=False),
        sa.Column("first_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["tool_id"], ["tools.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("tool_id", "version", name="uq_tool_versions_tool_version"),
    )
    op.create_index(op.f("ix_tool_versions_tool_id"), "tool_versions", ["tool_id"], unique=False)

    cached = sa.table(
        "tools",
        sa.column("id", sa.Uuid()),
        sa.column("title", sa.String()),
        sa.column("description", sa.String()),
        sa.column("input_schema", sa.JSON()),
        sa.column("annotations", sa.JSON()),
        sa.column("schema_hash", sa.String()),
    )
    now = datetime.now(UTC)
    rows = [
        {
            "id": uuid.uuid4(),
            "tool_id": tool.id,
            "version": 1,
            "title": tool.title,
            "description": tool.description,
            "input_schema": tool.input_schema,
            "annotations": tool.annotations,
            "schema_hash": tool.schema_hash,
            "changes": [],
            "first_seen_at": now,
        }
        for tool in op.get_bind().execute(sa.select(cached))
    ]
    if rows:
        op.bulk_insert(versions, rows)

    with op.batch_alter_table("audit_records") as batch:
        batch.add_column(sa.Column("tool_version", sa.Integer(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("audit_records") as batch:
        batch.drop_column("tool_version")
    op.drop_index(op.f("ix_tool_versions_tool_id"), table_name="tool_versions")
    op.drop_table("tool_versions")
    with op.batch_alter_table("tools") as batch:
        for column in _TOOL_COLUMNS:
            batch.drop_column(column)
