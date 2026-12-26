"""ask turns: the whole answer, sealed, while something it quotes is private

Additive only. Empty for a turn that quotes nothing private (`entry/private_answers.py`). An older version looked
through the saved answers for private notes and decks only, so the vault is asked to look once more, for documents.

Revision ID: f3c6a9e2b7d4
Revises: d4f7b2a9c6e1
Create Date: 2026-12-26

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# Read off this module by attribute name by Alembic's ScriptDirectory (the
# baseline migration's comment says why __all__ names them).
__all__ = ["revision", "down_revision", "branch_labels", "depends_on"]
revision: str = "f3c6a9e2b7d4"
down_revision: Union[str, Sequence[str], None] = "d4f7b2a9c6e1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _existing_columns() -> set:
    """What `ask_turns` already has: `_add_missing_columns()` runs ahead of Alembic on a launch, so a plain `add_column`
    would fail with "duplicate column name". Empty when there is no such table: a launch makes it whole."""
    return {row[1] for row in op.get_bind().exec_driver_sql('PRAGMA table_info("ask_turns")')}


def upgrade() -> None:
    """Upgrade schema."""
    columns = _existing_columns()
    if columns and "sealed_answer" not in columns:
        with op.batch_alter_table("ask_turns", schema=None) as batch_op:
            batch_op.add_column(sa.Column("sealed_answer", sa.Text(), nullable=False, server_default=""))
    vault = {row[1] for row in op.get_bind().exec_driver_sql('PRAGMA table_info("vault")')}
    if "answers_checked_at" in vault:
        op.execute("UPDATE vault SET answers_checked_at = NULL")


def downgrade() -> None:
    """Downgrade schema."""
    if "sealed_answer" in _existing_columns():
        with op.batch_alter_table("ask_turns", schema=None) as batch_op:
            batch_op.drop_column("sealed_answer")
