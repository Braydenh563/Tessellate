"""conversations: forked_from_id and forked_at_turn, the tree of forks

Additive only (L-chat-1654). Both NULL on every existing row, which is the
honest answer: a fork made before this recorded nothing about its parent.

Revision ID: b7d2f4a9c1e3
Revises: a3e5c7d9b1f4
Create Date: 2026-12-21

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
revision: str = "b7d2f4a9c1e3"
down_revision: Union[str, Sequence[str], None] = "a3e5c7d9b1f4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

COLUMNS = ("forked_from_id", "forked_at_turn")


def _existing_columns() -> set:
    """What `conversations` already has: `_add_missing_columns()` in
    `core/database.py` runs ahead of this step, so the columns are usually
    there already and a plain `add_column` would fail on the duplicate."""
    bind = op.get_bind()
    return {row[1] for row in bind.exec_driver_sql('PRAGMA table_info("conversations")')}


def upgrade() -> None:
    """Upgrade schema."""
    if "conversations" not in sa.inspect(op.get_bind()).get_table_names():
        return  # an old database without chats: `create_all` makes the table whole
    missing = [name for name in COLUMNS if name not in _existing_columns()]
    if missing:
        with op.batch_alter_table("conversations", schema=None) as batch_op:
            for name in missing:
                batch_op.add_column(sa.Column(name, sa.Integer(), nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    present = [name for name in COLUMNS if name in _existing_columns()]  # none when the table is absent
    if present:
        with op.batch_alter_table("conversations", schema=None) as batch_op:
            for name in present:
                batch_op.drop_column(name)
