"""whiteboard_nodes, whiteboard_objects: the board outbox's key on a create (L-whiteboard-109)

Additive only. A card or a board object (a text box, a frame, an image) made
while the server could not be reached is sent again when it is back, with the
`client_key` it was first sent with, so a resend whose answer was lost answers
with the row already made, as a sketch's does (b7e2d9c4a1f6). Every existing
row keeps NULL.

Revision ID: c3a8f1e5d290
Revises: b7e2d9c4a1f6
Create Date: 2026-12-12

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
revision: str = "c3a8f1e5d290"
down_revision: Union[str, Sequence[str], None] = "b7e2d9c4a1f6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TABLES = ("whiteboard_nodes", "whiteboard_objects")


def _existing_columns(table: str) -> set:
    """What `table` already has.

    `_add_missing_columns()` runs on every startup ahead of the Alembic step, so
    on most databases the column is already there and a plain `add_column`
    would fail with "duplicate column name".
    """
    bind = op.get_bind()
    return {row[1] for row in bind.exec_driver_sql(f'PRAGMA table_info("{table}")')}


def upgrade() -> None:
    """Upgrade schema."""
    for table in TABLES:
        if "client_key" not in _existing_columns(table):
            with op.batch_alter_table(table, schema=None) as batch_op:
                batch_op.add_column(sa.Column("client_key", sa.String(length=80), nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    for table in TABLES:
        if "client_key" in _existing_columns(table):
            op.get_bind().exec_driver_sql(f"DROP INDEX IF EXISTS ix_{table}_client_key")
            with op.batch_alter_table(table, schema=None) as batch_op:
                batch_op.drop_column("client_key")
