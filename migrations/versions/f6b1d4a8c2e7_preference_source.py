"""user_preferences: who proposed a suggested preference (L-chat-355)

Additive only. `source` is "" (Atlas in a chat), "mcp:<client>" or "outside"; every
existing preference stays "".

Revision ID: f6b1d4a8c2e7
Revises: d8a2c6e4f1b3
Create Date: 2026-12-06

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
#
# Read off this module by attribute name by Alembic's ScriptDirectory, never
# imported anywhere in this repo: the baseline migration's own comment
# explains why CodeQL calls these unused and why __all__ answers it without
# changing any behaviour.
__all__ = ["revision", "down_revision", "branch_labels", "depends_on"]
revision: str = "f6b1d4a8c2e7"
down_revision: Union[str, Sequence[str], None] = "d8a2c6e4f1b3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _existing_columns() -> set:
    """What `user_preferences` already has.

    The same guard as the grounding migration's, for the same reason:
    `_add_missing_columns()` in `core/database.py` runs on every startup ahead
    of the Alembic step, so on most databases the column is already there and
    a plain `add_column` would fail with "duplicate column name" and leave
    `alembic_version` stuck.
    """
    bind = op.get_bind()
    return {row[1] for row in bind.exec_driver_sql('PRAGMA table_info("user_preferences")')}


def upgrade() -> None:
    """Upgrade schema."""
    if "source" not in _existing_columns():
        with op.batch_alter_table("user_preferences", schema=None) as batch_op:
            batch_op.add_column(sa.Column("source", sa.String(length=60), nullable=False, server_default=""))


def downgrade() -> None:
    """Downgrade schema."""
    if "source" in _existing_columns():
        with op.batch_alter_table("user_preferences", schema=None) as batch_op:
            batch_op.drop_column("source")
