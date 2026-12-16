"""Let a management audit record name the user it acted on.

Expand-only: ``audit_records`` gains a nullable, indexed ``target_user_id``. It has no
foreign key, because it names a user that may since have been deleted: the record of a
user's deletion is the one place the deleted id remains. Existing records have no target,
and the previous release ignores the column.

Downgrade drops the column, and with it which user each deletion record removed.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0021"
down_revision: str | None = "0020"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("audit_records", sa.Column("target_user_id", sa.Uuid(), nullable=True))
    op.create_index("ix_audit_target_user_id", "audit_records", ["target_user_id"])


def downgrade() -> None:
    op.drop_index("ix_audit_target_user_id", table_name="audit_records")
    op.drop_column("audit_records", "target_user_id")
