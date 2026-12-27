"""reminders: the zone a repeat is counted in, when it is not the person's

Additive only. Null for every existing reminder: each repeats on the person's own clock, as before.

Revision ID: e8b3c5a1f7d4
Revises: d4f7b2a9c6e1
Create Date: 2026-12-26

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# Read off this module by attribute name by Alembic's ScriptDirectory (the
# baseline migration's comment says why __all__ names them).
__all__ = ["revision", "down_revision", "branch_labels", "depends_on"]
revision: str = "e8b3c5a1f7d4"
down_revision: Union[str, Sequence[str], None] = "d4f7b2a9c6e1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _existing_columns() -> set:
    """What `reminders` already has: `_add_missing_columns()` runs ahead of Alembic on a launch, so a plain
    `add_column` would fail with "duplicate column name". Empty when there is no such table: a launch makes it whole."""
    return {row[1] for row in op.get_bind().exec_driver_sql('PRAGMA table_info("reminders")')}


def upgrade() -> None:
    """Upgrade schema."""
    columns = _existing_columns()
    if columns and "repeat_zone" not in columns:
        with op.batch_alter_table("reminders", schema=None) as batch_op:
            batch_op.add_column(sa.Column("repeat_zone", sa.String(length=120), nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    if "repeat_zone" in _existing_columns():
        with op.batch_alter_table("reminders", schema=None) as batch_op:
            batch_op.drop_column("repeat_zone")
