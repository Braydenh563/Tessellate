"""promise_marks: a promise marked done, set aside or opened again by hand

Additive only: a new table, empty until somebody marks one.

Revision ID: c4d8e1f7a2b9
Revises: b7e3c9a1d5f2
Create Date: 2026-12-22

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


__all__ = ["revision", "down_revision", "branch_labels", "depends_on"]
revision: str = "c4d8e1f7a2b9"
down_revision: Union[str, Sequence[str], None] = "b7e3c9a1d5f2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema. `create_all()` runs ahead of Alembic on startup, so the table is usually there already."""
    if "promise_marks" in set(sa.inspect(op.get_bind()).get_table_names()):
        return
    op.create_table(
        "promise_marks",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("entry_id", sa.Integer(), nullable=False),
        sa.Column("key", sa.String(length=24), nullable=False),
        sa.Column("state", sa.String(length=12), nullable=False),
        sa.Column("at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["entry_id"], ["entries.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("entry_id", "key", name="uq_promise_mark"),
    )
    op.create_index(op.f("ix_promise_marks_entry_id"), "promise_marks", ["entry_id"])


def downgrade() -> None:
    op.drop_table("promise_marks")
