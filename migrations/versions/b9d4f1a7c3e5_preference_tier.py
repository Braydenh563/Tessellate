"""user_preferences.tier: core, recall or archive

Additive only (L-chat-845): "core" on every existing row, which is what each already was (carried on every turn).

Revision ID: b9d4f1a7c3e5
Revises: e4b8c2a6d1f3
Create Date: 2026-12-20

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic. See the baseline migration for why
# __all__ names them.
__all__ = ["revision", "down_revision", "branch_labels", "depends_on"]
revision: str = "b9d4f1a7c3e5"
down_revision: Union[str, Sequence[str], None] = "e4b8c2a6d1f3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _existing_columns(table: str) -> set:
    """`_add_missing_columns()` in `core/database.py` runs ahead of Alembic on every startup, so the column is
    usually there already; a plain `add_column` would then fail with "duplicate column name"."""
    bind = op.get_bind()
    return {row[1] for row in bind.exec_driver_sql(f'PRAGMA table_info("{table}")')}


def upgrade() -> None:
    """Upgrade schema."""
    if "tier" not in _existing_columns("user_preferences"):
        with op.batch_alter_table("user_preferences", schema=None) as batch_op:
            batch_op.add_column(sa.Column("tier", sa.String(length=8), nullable=False, server_default="core"))


def downgrade() -> None:
    """Downgrade schema."""
    op.execute("DROP VIEW IF EXISTS readings")
    if "tier" in _existing_columns("user_preferences"):
        with op.batch_alter_table("user_preferences", schema=None) as batch_op:
            batch_op.drop_column("tier")
