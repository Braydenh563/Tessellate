"""bookmarks, goals, contacts: when it went to the bin

Additive only. A nullable `deleted_at` on each; NULL is "not in the bin", which
is every existing row (L-general-3330).

Revision ID: e7a2c4f9b1d6
Revises: d4a8f2c6e1b9
Create Date: 2026-12-22

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic (read by attribute name; see the baseline migration).
__all__ = ["revision", "down_revision", "branch_labels", "depends_on"]
revision: str = "e7a2c4f9b1d6"
down_revision: Union[str, Sequence[str], None] = "d4a8f2c6e1b9"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


_TABLES = ("bookmarks", "goals", "contacts")


def _columns(table: str) -> set:
    """What the table already has: `_add_missing_columns()` runs ahead of
    Alembic on every start, so the column is usually there already."""
    bind = op.get_bind()
    return {row[1] for row in bind.exec_driver_sql(f'PRAGMA table_info("{table}")')}


def upgrade() -> None:
    """Upgrade schema."""
    for table in _TABLES:
        columns = _columns(table)
        # No table means nothing to add to: `create_all` makes it with the column.
        if columns and "deleted_at" not in columns:
            with op.batch_alter_table(table, schema=None) as batch_op:
                batch_op.add_column(sa.Column("deleted_at", sa.DateTime(), nullable=True))


def downgrade() -> None:
    """Downgrade schema: what is in the bin comes out of it, since nothing would hide it."""
    for table in _TABLES:
        if "deleted_at" in _columns(table):
            # Not a batch: that rebuilds the table and reads every table it points at, and an old file may lack one.
            op.drop_column(table, "deleted_at")
