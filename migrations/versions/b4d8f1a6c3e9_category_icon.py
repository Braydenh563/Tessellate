"""categories: an icon of their own (L-ui-modernisation-1379)

Additive only. A nullable `icon` (`ph-` and a Phosphor name, or one emoji);
NULL draws the colour dot, which every existing category keeps.

Revision ID: b4d8f1a6c3e9
Revises: f2a8c4e6b1d3
Create Date: 2026-12-21

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic (read by attribute name; see the baseline migration).
__all__ = ["revision", "down_revision", "branch_labels", "depends_on"]
revision: str = "b4d8f1a6c3e9"
down_revision: Union[str, Sequence[str], None] = "f2a8c4e6b1d3"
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
    if columns and "icon" not in columns:
        with op.batch_alter_table("categories", schema=None) as batch_op:
            batch_op.add_column(sa.Column("icon", sa.String(length=40), nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    if "icon" in _existing_columns():
        with op.batch_alter_table("categories", schema=None) as batch_op:
            batch_op.drop_column("icon")
