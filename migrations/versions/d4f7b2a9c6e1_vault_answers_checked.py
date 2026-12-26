"""vault: when the saved answers were looked through for private words

Additive only. Null for a vault made before this, so its next unlock does it once (`entry/private_answers.sweep`).

Revision ID: d4f7b2a9c6e1
Revises: c9e4a7b2f5d8
Create Date: 2026-12-26

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# Read off this module by attribute name by Alembic's ScriptDirectory (the
# baseline migration's comment says why __all__ names them).
__all__ = ["revision", "down_revision", "branch_labels", "depends_on"]
revision: str = "d4f7b2a9c6e1"
down_revision: Union[str, Sequence[str], None] = "c9e4a7b2f5d8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _existing_columns() -> set:
    """What `vault` already has: `_add_missing_columns()` runs ahead of Alembic on a launch, so a plain `add_column`
    would fail with "duplicate column name". Empty when there is no such table: a launch makes it whole."""
    return {row[1] for row in op.get_bind().exec_driver_sql('PRAGMA table_info("vault")')}


def upgrade() -> None:
    """Upgrade schema."""
    columns = _existing_columns()
    if columns and "answers_checked_at" not in columns:
        with op.batch_alter_table("vault", schema=None) as batch_op:
            batch_op.add_column(sa.Column("answers_checked_at", sa.DateTime(), nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    if "answers_checked_at" in _existing_columns():
        with op.batch_alter_table("vault", schema=None) as batch_op:
            batch_op.drop_column("answers_checked_at")
