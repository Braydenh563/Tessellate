"""document_newer_state: where "Since you wrote this" reads from on a document

Additive only: one column, empty until the person marks a page.

Revision ID: d9a2f6b1c8e3
Revises: c4d8e1f7a2b9
Create Date: 2026-12-22

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


__all__ = ["revision", "down_revision", "branch_labels", "depends_on"]
revision: str = "d9a2f6b1c8e3"
down_revision: Union[str, Sequence[str], None] = "c4d8e1f7a2b9"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema. The additive auto-migrator runs ahead of Alembic on startup, so the column is usually there."""
    if "newer_state" in {column["name"] for column in sa.inspect(op.get_bind()).get_columns("documents")}:
        return
    op.add_column("documents", sa.Column("newer_state", sa.Text(), server_default="", nullable=False))


def downgrade() -> None:
    op.drop_column("documents", "newer_state")
