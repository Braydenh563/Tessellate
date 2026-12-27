"""goals: a space, and private of their own (L-general-8440)

Additive only. A goal that is there has no space (NULL) and shows as before; `is_private` is off.

Revision ID: e5b1f7c3a9d2
Revises: e8b3c5a1f7d4
Create Date: 2026-12-26

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# Read off this module by attribute name by Alembic's ScriptDirectory (the
# baseline migration's comment says why __all__ names them).
__all__ = ["revision", "down_revision", "branch_labels", "depends_on"]
revision: str = "e5b1f7c3a9d2"
down_revision: Union[str, Sequence[str], None] = "e8b3c5a1f7d4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _existing(kind: str, table: str) -> set:
    """What the table already has: `create_all` and `_add_missing_columns()` run ahead of Alembic on a launch."""
    return {row[1] for row in op.get_bind().exec_driver_sql(f'PRAGMA {kind}("{table}")')}


def upgrade() -> None:
    """Upgrade schema."""
    columns = _existing("table_info", "goals")
    if not columns:
        return  # no goals table yet: `create_all` makes it whole
    with op.batch_alter_table("goals", schema=None) as batch_op:
        if "workspace_id" not in columns:
            batch_op.add_column(sa.Column("workspace_id", sa.String(), nullable=True))
        if "is_private" not in columns:
            batch_op.add_column(sa.Column("is_private", sa.Boolean(), server_default="0", nullable=False))
    if "ix_goals_workspace_id" not in _existing("index_list", "goals"):
        op.create_index("ix_goals_workspace_id", "goals", ["workspace_id"])


def downgrade() -> None:
    """Downgrade schema."""
    if "ix_goals_workspace_id" in _existing("index_list", "goals"):
        op.drop_index("ix_goals_workspace_id", table_name="goals")
    columns = _existing("table_info", "goals")
    with op.batch_alter_table("goals", schema=None) as batch_op:
        for name in ("workspace_id", "is_private"):
            if name in columns:
                batch_op.drop_column(name)
