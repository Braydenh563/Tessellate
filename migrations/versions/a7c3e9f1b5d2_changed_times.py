"""media_uploads and goals: when the row was last changed (L-general-4797)

Additive only. `updated_at` is empty for every row until it is next changed;
a sync then goes by the time the row was made.

Revision ID: a7c3e9f1b5d2
Revises: d4a8f2c6e1b9
Create Date: 2026-12-23

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic (read by attribute name; see the baseline migration).
__all__ = ["revision", "down_revision", "branch_labels", "depends_on"]
revision: str = "a7c3e9f1b5d2"
down_revision: Union[str, Sequence[str], None] = "d4a8f2c6e1b9"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_TABLES = ("media_uploads", "goals")


def _existing_columns(table: str) -> set:
    """What the table already has: `_add_missing_columns()` runs ahead of
    Alembic on every start, so the column is usually there already."""
    bind = op.get_bind()
    return {row[1] for row in bind.exec_driver_sql(f'PRAGMA table_info("{table}")')}


def upgrade() -> None:
    """Upgrade schema."""
    for table in _TABLES:
        columns = _existing_columns(table)
        if columns and "updated_at" not in columns:
            with op.batch_alter_table(table, schema=None) as batch_op:
                batch_op.add_column(sa.Column("updated_at", sa.DateTime(), nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    # The app's `readings` view (core/readings.py, remade on every start) reads media_uploads, which the rebuild renames.
    op.execute("DROP VIEW IF EXISTS readings")
    for table in _TABLES:
        if "updated_at" in _existing_columns(table):
            # The rebuild copies the table alone: a table it points at may not be here yet (the app makes those itself).
            with op.batch_alter_table(table, schema=None, reflect_kwargs={"resolve_fks": False}) as batch_op:
                batch_op.drop_column("updated_at")
