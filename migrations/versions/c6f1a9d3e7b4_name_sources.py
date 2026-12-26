"""entities, entity_mentions: who made a mention, another name and a person (`entry/name_sources.py`)

Additive only. NULL is "not known", which is what every row from before has, and such a row is kept.

Revision ID: c6f1a9d3e7b4
Revises: b3d8f1a6c2e4
Create Date: 2026-12-26

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic (read by attribute name; see the baseline migration).
__all__ = ["revision", "down_revision", "branch_labels", "depends_on"]
revision: str = "c6f1a9d3e7b4"
down_revision: Union[str, Sequence[str], None] = "b3d8f1a6c2e4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_NEW = (
    ("entities", "made_by", sa.Integer()),
    ("entities", "names_from", sa.JSON()),
    ("entity_mentions", "found_by", sa.String(length=8)),
)


def _existing_columns(table: str) -> set:
    """What the table already has: `_add_missing_columns()` runs ahead of
    Alembic on every start, so the columns are usually there already."""
    return {row[1] for row in op.get_bind().exec_driver_sql(f'PRAGMA table_info("{table}")')}


def upgrade() -> None:
    """Upgrade schema."""
    for table, column, kind in _NEW:
        columns = _existing_columns(table)
        if columns and column not in columns:
            with op.batch_alter_table(table, schema=None) as batch_op:
                batch_op.add_column(sa.Column(column, kind, nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    for table, column, _ in _NEW:
        if column in _existing_columns(table):
            # The rebuild copies the table alone: a table it points at may not be here yet (the app makes those itself).
            with op.batch_alter_table(table, schema=None, reflect_kwargs={"resolve_fks": False}) as batch_op:
                batch_op.drop_column(column)
