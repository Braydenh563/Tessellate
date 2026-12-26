"""document_vectors: a vector per section of a document (L-chat-837)

Additive only: a new table, filled in the background from the documents
already there.

Revision ID: b3d8f1a6c2e4
Revises: a7c3e9f1b5d2
Create Date: 2026-12-23

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic. See the baseline migration for why
# __all__ names them.
__all__ = ["revision", "down_revision", "branch_labels", "depends_on"]
revision: str = "b3d8f1a6c2e4"
down_revision: Union[str, Sequence[str], None] = "a7c3e9f1b5d2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _tables() -> set:
    """`create_all()` runs ahead of Alembic on startup, so the table is
    usually there already."""
    return set(sa.inspect(op.get_bind()).get_table_names())


def upgrade() -> None:
    """Upgrade schema."""
    if "document_vectors" in _tables():
        return
    op.create_table(
        "document_vectors",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("document_id", sa.Integer(), nullable=False),
        sa.Column("ordinal", sa.Integer(), nullable=False),
        sa.Column("start", sa.Integer(), nullable=False),
        sa.Column("end", sa.Integer(), nullable=False),
        sa.Column("stale", sa.Boolean(), nullable=False),
        sa.Column("digest", sa.String(length=32), nullable=False),
        sa.Column("embedding", sa.LargeBinary(), nullable=False),
        sa.Column("dim", sa.Integer(), nullable=False),
        sa.Column("model_version", sa.String(length=200), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sqlite_autoincrement=True,
    )
    op.create_index("ix_document_vectors_document_id", "document_vectors", ["document_id"])
    op.create_index("ix_document_vectors_stale", "document_vectors", ["stale"])


def downgrade() -> None:
    """Downgrade schema."""
    if "document_vectors" in _tables():
        op.drop_table("document_vectors")
