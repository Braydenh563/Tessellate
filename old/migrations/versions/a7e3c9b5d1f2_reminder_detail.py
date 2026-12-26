"""reminders: description, location, people, importance

Additive only. Empty text and a normal importance on every existing row, which
is the honest answer: nothing recorded any of it.

Revision ID: a7e3c9b5d1f2
Revises: a1d5e8c3f7b2
Create Date: 2026-12-20

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
__all__ = ["revision", "down_revision", "branch_labels", "depends_on"]
revision: str = "a7e3c9b5d1f2"
down_revision: Union[str, Sequence[str], None] = "a1d5e8c3f7b2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_COLUMNS = (
    ("description", sa.Text(), ""),
    ("location", sa.String(200), ""),
    ("people", sa.Text(), "[]"),
    ("importance", sa.String(10), "normal"),
)


def _existing_columns() -> set:
    """What `reminders` already has: `_add_missing_columns()` runs ahead of this on every startup."""
    bind = op.get_bind()
    return {row[1] for row in bind.exec_driver_sql('PRAGMA table_info("reminders")')}


def upgrade() -> None:
    """Upgrade schema."""
    have = _existing_columns()
    with op.batch_alter_table("reminders", schema=None) as batch_op:
        for name, kind, default in _COLUMNS:
            if name not in have:
                batch_op.add_column(sa.Column(name, kind, nullable=False, server_default=default))


def downgrade() -> None:
    """Downgrade schema."""
    have = _existing_columns()
    with op.batch_alter_table("reminders", schema=None) as batch_op:
        for name, _kind, _default in _COLUMNS:
            if name in have:
                batch_op.drop_column(name)
