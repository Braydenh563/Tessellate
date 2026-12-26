"""categories: the icon the app chose, kept beside the person's

Additive only. A nullable `auto_icon`; NULL is "not chosen yet", so every
existing category is settled the next time the list is read. `icon` stays the
person's own pick.

Revision ID: c9e3a7d1b5f2
Revises: d3b7e1f9a5c4
Create Date: 2026-12-22

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic (read by attribute name; see the baseline migration).
__all__ = ["revision", "down_revision", "branch_labels", "depends_on"]
revision: str = "c9e3a7d1b5f2"
down_revision: Union[str, Sequence[str], None] = "d3b7e1f9a5c4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _existing_columns() -> set:
    """What `categories` already has: `_add_missing_columns()` runs ahead of
    Alembic on every start, so the column is usually there already (the
    colour migration's guard, for the same reason)."""
    bind = op.get_bind()
    return {row[1] for row in bind.exec_driver_sql('PRAGMA table_info("categories")')}


def upgrade() -> None:
    """Upgrade schema."""
    columns = _existing_columns()
    # No table means nothing to add to: a database older than categories gets
    # the column when `create_all` makes the table.
    if columns and "auto_icon" not in columns:
        with op.batch_alter_table("categories", schema=None) as batch_op:
            batch_op.add_column(sa.Column("auto_icon", sa.String(length=40), nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    if "auto_icon" in _existing_columns():
        with op.batch_alter_table("categories", schema=None) as batch_op:
            batch_op.drop_column("auto_icon")
