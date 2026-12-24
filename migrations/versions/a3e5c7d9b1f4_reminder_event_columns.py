"""reminders: kind, end_at (calendar events)

Additive only. Every existing row is a reminder (`kind` "reminder"), with no end:
which is what each was. An event's place and people are the reminder detail's `location`
and `people` (a7e3c9b5d1f2), so they are not added again. Decision 27 (TIMELINE_PLAN) holds, an
event is a reminder row, not a table.

Revision ID: a3e5c7d9b1f4
Revises: c5a9e2d7b4f1
Create Date: 2026-12-20

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# Read off this module by attribute name by Alembic's ScriptDirectory; see the
# baseline migration's comment on why `__all__` answers CodeQL's "unused".
__all__ = ["revision", "down_revision", "branch_labels", "depends_on"]
revision: str = "a3e5c7d9b1f4"
down_revision: Union[str, Sequence[str], None] = "c5a9e2d7b4f1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _existing_columns() -> set:
    """What `reminders` already has: `_add_missing_columns()` runs on every
    startup ahead of this step, so a plain `add_column` would fail with
    "duplicate column name" and leave `alembic_version` stuck."""
    bind = op.get_bind()
    return {row[1] for row in bind.exec_driver_sql('PRAGMA table_info("reminders")')}


def upgrade() -> None:
    """Upgrade schema."""
    have = _existing_columns()
    columns = [
        sa.Column("kind", sa.String(length=10), nullable=False, server_default="reminder"),
        sa.Column("end_at", sa.DateTime(), nullable=True),
    ]
    missing = [column for column in columns if column.name not in have]
    if missing:
        with op.batch_alter_table("reminders", schema=None) as batch_op:
            for column in missing:
                batch_op.add_column(column)


def downgrade() -> None:
    """Downgrade schema."""
    have = _existing_columns()
    with op.batch_alter_table("reminders", schema=None) as batch_op:
        for name in ("end_at", "kind"):
            if name in have:
                batch_op.drop_column(name)
