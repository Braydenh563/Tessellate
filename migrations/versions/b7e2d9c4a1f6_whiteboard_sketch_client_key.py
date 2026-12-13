"""whiteboard_sketches: the board outbox's key on a create (L-whiteboard-109)

Additive only. A sketch drawn while the server could not be reached is sent again
when it is back, with the `client_key` it was first sent with, so a resend whose
answer was lost answers with the sketch already made. Every existing sketch keeps
NULL.

Revision ID: b7e2d9c4a1f6
Revises: f6b1d4a8c2e7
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
revision: str = "b7e2d9c4a1f6"
down_revision: Union[str, Sequence[str], None] = "f6b1d4a8c2e7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _existing_columns() -> set:
    """What `whiteboard_sketches` already has.

    `_add_missing_columns()` runs on every startup ahead of the Alembic step, so
    on most databases the column is already there and a plain `add_column`
    would fail with "duplicate column name".
    """
    bind = op.get_bind()
    return {row[1] for row in bind.exec_driver_sql('PRAGMA table_info("whiteboard_sketches")')}


def upgrade() -> None:
    """Upgrade schema."""
    if "client_key" not in _existing_columns():
        with op.batch_alter_table("whiteboard_sketches", schema=None) as batch_op:
            batch_op.add_column(sa.Column("client_key", sa.String(length=80), nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    if "client_key" in _existing_columns():
        op.get_bind().exec_driver_sql("DROP INDEX IF EXISTS ix_whiteboard_sketches_client_key")
        with op.batch_alter_table("whiteboard_sketches", schema=None) as batch_op:
            batch_op.drop_column("client_key")
