"""citation_styles: the .csl files a person added

A new table only; `create_all` makes it on a launch, so this upgrades a database that never ran one.

Revision ID: e7a1c4d9b2f5
Revises: d4f7b2a9c6e1
Create Date: 2026-12-26

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# Read off this module by attribute name by Alembic's ScriptDirectory (the
# baseline migration's comment says why __all__ names them).
__all__ = ["revision", "down_revision", "branch_labels", "depends_on"]
revision: str = "e7a1c4d9b2f5"
down_revision: Union[str, Sequence[str], None] = "d4f7b2a9c6e1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _exists() -> bool:
    return bool(list(op.get_bind().exec_driver_sql('PRAGMA table_info("citation_styles")')))


def upgrade() -> None:
    """Upgrade schema."""
    if _exists():
        return
    op.create_table(
        "citation_styles",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("slug", sa.String(length=40), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("csl", sa.Text(), nullable=False),
        sa.Column("added_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_citation_styles_slug", "citation_styles", ["slug"], unique=True)


def downgrade() -> None:
    """Downgrade schema."""
    if _exists():
        op.drop_index("ix_citation_styles_slug", table_name="citation_styles")
        op.drop_table("citation_styles")
