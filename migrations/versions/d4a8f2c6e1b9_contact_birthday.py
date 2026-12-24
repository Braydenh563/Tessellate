"""contacts: a birthday (L-general-4686)

Additive only. `birthday` is sealed text, empty for every existing contact;
a date typed in a "birthday" field is still read from there.

Revision ID: d4a8f2c6e1b9
Revises: e8c4a1d6b3f9
Create Date: 2026-12-22

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic (read by attribute name; see the baseline migration).
__all__ = ["revision", "down_revision", "branch_labels", "depends_on"]
revision: str = "d4a8f2c6e1b9"
down_revision: Union[str, Sequence[str], None] = "e8c4a1d6b3f9"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _existing_columns() -> set:
    """What `contacts` already has: `_add_missing_columns()` runs ahead of
    Alembic on every start, so the column is usually there already."""
    bind = op.get_bind()
    return {row[1] for row in bind.exec_driver_sql('PRAGMA table_info("contacts")')}


def upgrade() -> None:
    """Upgrade schema."""
    columns = _existing_columns()
    if columns and "birthday" not in columns:
        with op.batch_alter_table("contacts", schema=None) as batch_op:
            batch_op.add_column(sa.Column("birthday", sa.Text(), nullable=False, server_default=""))


def downgrade() -> None:
    """Downgrade schema."""
    if "birthday" in _existing_columns():
        # The rebuild copies the table alone: a table it points at may not be here yet (the app makes those itself).
        with op.batch_alter_table("contacts", schema=None, reflect_kwargs={"resolve_fks": False}) as batch_op:
            batch_op.drop_column("birthday")
