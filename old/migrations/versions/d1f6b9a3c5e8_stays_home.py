"""stays_home: rows no sync sends once their private note is gone (L-general-3191)

Additive only: a new table, empty until a private note with a reminder or saved link is deleted for good.

Revision ID: d1f6b9a3c5e8
Revises: c4d8e1f7a2b9
Create Date: 2026-12-22

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic. See the baseline migration for why __all__ names them.
__all__ = ["revision", "down_revision", "branch_labels", "depends_on"]
revision: str = "d1f6b9a3c5e8"
down_revision: Union[str, Sequence[str], None] = "c4d8e1f7a2b9"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _tables() -> set:
    """`create_all()` runs ahead of Alembic on startup, so the table is usually there already."""
    return set(sa.inspect(op.get_bind()).get_table_names())


def upgrade() -> None:
    """Upgrade schema."""
    if "stays_home" not in _tables():
        op.create_table(
            "stays_home",
            sa.Column("kind", sa.String(length=20), nullable=False),
            sa.Column("row_id", sa.Integer(), nullable=False),
            sa.PrimaryKeyConstraint("kind", "row_id"),
        )


def downgrade() -> None:
    """Downgrade schema."""
    if "stays_home" in _tables():
        op.drop_table("stays_home")
