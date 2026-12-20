"""entries: filing_proposal

Additive only (L-general-600 follow-up): the new category a model proposed for a note is kept with the
note, so the chip survives a restart. "" on every existing row: none had one.

Revision ID: f6d9b2c4a8e1
Revises: e5c8a3f7b2d4
Create Date: 2026-12-20

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


__all__ = ["revision", "down_revision", "branch_labels", "depends_on"]
revision: str = "f6d9b2c4a8e1"
down_revision: Union[str, Sequence[str], None] = "e5c8a3f7b2d4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _existing_columns(table: str) -> set:
    """`_add_missing_columns()` runs ahead of Alembic on every startup, so the column is usually there."""
    bind = op.get_bind()
    return {row[1] for row in bind.exec_driver_sql(f'PRAGMA table_info("{table}")')}


def upgrade() -> None:
    """Upgrade schema."""
    if "filing_proposal" not in _existing_columns("entries"):
        with op.batch_alter_table("entries", schema=None) as batch_op:
            batch_op.add_column(sa.Column("filing_proposal", sa.String(length=80), nullable=False, server_default=""))


def downgrade() -> None:
    """Downgrade schema."""
    if "filing_proposal" in _existing_columns("entries"):
        with op.batch_alter_table("entries", schema=None) as batch_op:
            batch_op.drop_column("filing_proposal")
