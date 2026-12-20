"""reminders: kind, end_at, place, people (calendar events)

Additive only. Every existing row is a reminder (`kind` "reminder"), with no end,
place or people: which is what each was. Decision 27 (TIMELINE_PLAN) holds, an
event is a reminder row, not a table.

Revision ID: a3e5c7d9b1f4
Revises: f6d9b2c4a8e1
Create Date: 2026-12-20

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# Read off this module by attribute name by Alembic's ScriptDirectory; see the
# baseline migration's comment on why `__all__` answers CodeQL's "unused".
__all__ = ["revision", "down_revision", "branch_labels", "depends_on"]
revision: str = "a3e5c7d9b1f4"
down_revision: Union[str, Sequence[str], None] = "f6d9b2c4a8e1"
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
        sa.Column("place", sa.String(length=200), nullable=True),
        sa.Column("people", sa.String(length=500), nullable=True),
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
        for name in ("people", "place", "end_at", "kind"):
            if name in have:
                batch_op.drop_column(name)
