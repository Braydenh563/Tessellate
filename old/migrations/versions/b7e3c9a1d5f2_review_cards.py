"""review_cards: the spaced-repetition schedule, one row per question (L-chat-828)

Additive only: a new table, empty until a note is added to the review queue.

Revision ID: b7e3c9a1d5f2
Revises: f2a7c4e9b1d6
Create Date: 2026-12-21

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


__all__ = ["revision", "down_revision", "branch_labels", "depends_on"]
revision: str = "b7e3c9a1d5f2"
down_revision: Union[str, Sequence[str], None] = "f2a7c4e9b1d6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema. `create_all()` runs ahead of Alembic on startup, so the table is usually there already."""
    if "review_cards" in set(sa.inspect(op.get_bind()).get_table_names()):
        return
    op.create_table(
        "review_cards",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("entry_id", sa.Integer(), nullable=False),
        sa.Column("key", sa.String(length=24), nullable=False),
        sa.Column("due", sa.DateTime(), nullable=False),
        sa.Column("interval_days", sa.Integer(), nullable=False),
        sa.Column("ease", sa.Float(), nullable=False),
        sa.Column("reps", sa.Integer(), nullable=False),
        sa.Column("lapses", sa.Integer(), nullable=False),
        sa.Column("last_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["entry_id"], ["entries.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("entry_id", "key", name="uq_review_card"),
    )
    op.create_index(op.f("ix_review_cards_entry_id"), "review_cards", ["entry_id"])
    op.create_index(op.f("ix_review_cards_due"), "review_cards", ["due"])


def downgrade() -> None:
    op.drop_table("review_cards")
