"""Let a server choose its tool approval policy, and let an admin deactivate a tool.

Expand-only. ``mcp_servers`` gains ``tool_approval_policy``, null for every existing
server, which then inherits the gateway-wide default (``flag`` unless an admin sets
another). ``tools`` gains ``deactivated_at``, null for every existing tool, which stays
active. Nothing is backfilled, so serving is unchanged by the upgrade. The previous release
ignores both columns.

Downgrade drops both columns, and with them every server's own policy and every tool's
deactivation: each tool is then served as under ``flag``.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0020"
down_revision: str | None = "0019"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("mcp_servers") as batch:
        batch.add_column(sa.Column("tool_approval_policy", sa.String(), nullable=True))
    with op.batch_alter_table("tools") as batch:
        batch.add_column(sa.Column("deactivated_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("tools") as batch:
        batch.drop_column("deactivated_at")
    with op.batch_alter_table("mcp_servers") as batch:
        batch.drop_column("tool_approval_policy")
