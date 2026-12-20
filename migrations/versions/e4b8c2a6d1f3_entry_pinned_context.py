"""entries.pinned_context: a note kept in every chat and agent turn

Additive only (L-chat-846): false on every existing row, since no note was pinned as AI context before.

Revision ID: e4b8c2a6d1f3
Revises: f6d9b2c4a8e1
Create Date: 2026-12-20

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic. See the baseline migration for why
# __all__ names them.
__all__ = ["revision", "down_revision", "branch_labels", "depends_on"]
revision: str = "e4b8c2a6d1f3"
down_revision: Union[str, Sequence[str], None] = "f6d9b2c4a8e1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _existing_columns(table: str) -> set:
    """`_add_missing_columns()` in `core/database.py` runs ahead of Alembic on every startup, so the column is
    usually there already; a plain `add_column` would then fail with "duplicate column name"."""
    bind = op.get_bind()
    return {row[1] for row in bind.exec_driver_sql(f'PRAGMA table_info("{table}")')}


def upgrade() -> None:
    """Upgrade schema."""
    if "pinned_context" not in _existing_columns("entries"):
        with op.batch_alter_table("entries", schema=None) as batch_op:
            batch_op.add_column(sa.Column("pinned_context", sa.Boolean(), nullable=False, server_default="0"))


def downgrade() -> None:
    """Downgrade schema."""
    op.execute("DROP VIEW IF EXISTS readings")
    if "pinned_context" in _existing_columns("entries"):
        with op.batch_alter_table("entries", schema=None) as batch_op:
            batch_op.drop_column("pinned_context")
