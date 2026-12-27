"""bookmarks: facts, what a saved link's page says of itself

Additive only. JSON text, empty on every existing row until its page is
fetched again (L-documents-9600).

Revision ID: b8e3d1f6a4c7
Revises: d4f7b2a9c6e1
Create Date: 2026-12-27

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
revision: str = "b8e3d1f6a4c7"
down_revision: Union[str, Sequence[str], None] = "d4f7b2a9c6e1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _existing_columns() -> set:
    """What `bookmarks` already has.

    The same guard as the other additive migrations: `_add_missing_columns()`
    in `core/database.py` runs on every startup ahead of the Alembic step, so
    on most databases the column is already there and a plain `add_column`
    would fail with "duplicate column name" and leave `alembic_version` stuck.
    """
    bind = op.get_bind()
    return {row[1] for row in bind.exec_driver_sql('PRAGMA table_info("bookmarks")')}


def upgrade() -> None:
    """Upgrade schema."""
    columns = _existing_columns()  # none: a database older than the table, which the app then makes whole
    if columns and "facts" not in columns:
        with op.batch_alter_table("bookmarks", schema=None) as batch_op:
            batch_op.add_column(
                sa.Column("facts", sa.Text(), nullable=False, server_default="")
            )


def downgrade() -> None:
    """Downgrade schema."""
    if "facts" in _existing_columns():
        with op.batch_alter_table("bookmarks", schema=None) as batch_op:
            batch_op.drop_column("facts")
