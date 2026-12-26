"""reminders: the days a repeat leaves out

Additive only. `skip_dates` is null (none) for every existing reminder.

Revision ID: c9e4a7b2f5d8
Revises: b3d8f1a6c2e4
Create Date: 2026-12-26

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# Read off this module by attribute name by Alembic's ScriptDirectory (the
# baseline migration's comment says why __all__ names them).
__all__ = ["revision", "down_revision", "branch_labels", "depends_on"]
revision: str = "c9e4a7b2f5d8"
down_revision: Union[str, Sequence[str], None] = "b3d8f1a6c2e4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _existing_columns() -> set:
    """What `reminders` already has: `_add_missing_columns()` runs ahead of Alembic on a launch, so a plain
    `add_column` would fail with "duplicate column name"."""
    return {row[1] for row in op.get_bind().exec_driver_sql('PRAGMA table_info("reminders")')}


def upgrade() -> None:
    """Upgrade schema."""
    columns = _existing_columns()
    # No columns, no table: a file from before reminders gets it whole, later, from the models.
    if columns and "skip_dates" not in columns:
        with op.batch_alter_table("reminders", schema=None) as batch_op:
            batch_op.add_column(sa.Column("skip_dates", sa.Text(), nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    if "skip_dates" in _existing_columns():
        with op.batch_alter_table("reminders", schema=None) as batch_op:
            batch_op.drop_column("skip_dates")
