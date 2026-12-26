"""contacts.made_entity_id: the person entity a contact made itself

Additive only. NULL for every older row, which reads as "not known to be the app's": nothing of it is changed.

Revision ID: d5e9a2b7c4f1
Revises: c9e3a7d1b5f2
Create Date: 2026-12-22

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
#
# Read off this module by attribute name by Alembic's ScriptDirectory, never
# imported anywhere in this repo: the baseline migration's own comment
# explains why CodeQL calls these unused and why __all__ answers it without
# changing any behaviour.
__all__ = ["revision", "down_revision", "branch_labels", "depends_on"]
revision: str = "d5e9a2b7c4f1"
down_revision: Union[str, Sequence[str], None] = "c9e3a7d1b5f2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_COLUMNS = (("contacts", "made_entity_id", sa.Integer()),)


def _existing_columns(table: str) -> set:
    """What the table already has: `_add_missing_columns()` runs ahead of Alembic on most databases."""
    return {row[1] for row in op.get_bind().exec_driver_sql(f'PRAGMA table_info("{table}")')}


def upgrade() -> None:
    """Upgrade schema."""
    for table, column, kind in _COLUMNS:
        if column not in _existing_columns(table):
            with op.batch_alter_table(table, schema=None) as batch_op:
                batch_op.add_column(sa.Column(column, kind, nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    for table, column, _kind in _COLUMNS:
        if column in _existing_columns(table):
            #: Keys are not followed: a partly built notebook may not hold the table one points at.
            with op.batch_alter_table(table, schema=None, reflect_kwargs={"resolve_fks": False}) as batch_op:
                batch_op.drop_column(column)
