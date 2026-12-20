"""document_ask_turns: the AI panel's Ask thread, one row per exchange (L-documents-300)

Additive only: a new table, empty until a question is asked.

Revision ID: a1d5e8c3f7b2
Revises: f6d9b2c4a8e1
Create Date: 2026-12-20

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic. See the baseline migration for why
# __all__ names them.
__all__ = ["revision", "down_revision", "branch_labels", "depends_on"]
revision: str = "a1d5e8c3f7b2"
down_revision: Union[str, Sequence[str], None] = "f6d9b2c4a8e1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _tables() -> set:
    """`create_all()` runs ahead of Alembic on startup, so the table is usually there already."""
    return set(sa.inspect(op.get_bind()).get_table_names())


def upgrade() -> None:
    """Upgrade schema."""
    if "document_ask_turns" in _tables():
        return
    op.create_table(
        "document_ask_turns",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("document_id", sa.Integer(), nullable=False),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("answer", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["document_id"], ["documents.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_document_ask_turns_document_id", "document_ask_turns", ["document_id"])


def downgrade() -> None:
    """Downgrade schema."""
    if "document_ask_turns" in _tables():
        op.drop_table("document_ask_turns")
