"""activity_runs: the Activity panel's Agent runs kept across a reload (L-chat-1113)

Additive only: a new table, empty until a run ends. The panel's list lived in
the browser's memory, so a reload lost every run.

Revision ID: a8d2c6e4f1b3
Revises: c1f3a5e7b9d2
Create Date: 2026-12-21

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic. See the baseline migration for why
# __all__ names them.
__all__ = ["revision", "down_revision", "branch_labels", "depends_on"]
revision: str = "a8d2c6e4f1b3"
down_revision: Union[str, Sequence[str], None] = "c1f3a5e7b9d2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _tables() -> set:
    """`create_all()` runs ahead of Alembic on startup, so the table is
    usually there already."""
    return set(sa.inspect(op.get_bind()).get_table_names())


def upgrade() -> None:
    """Upgrade schema."""
    if "activity_runs" in _tables():
        return
    op.create_table(
        "activity_runs",
        sa.Column("run_id", sa.String(length=40), nullable=False),
        sa.Column("kind", sa.String(length=20), nullable=False),
        sa.Column("name", sa.String(length=400), nullable=False),
        sa.Column("icon", sa.String(length=40), nullable=False),
        sa.Column("state", sa.String(length=12), nullable=False),
        sa.Column("detail", sa.String(length=400), nullable=False),
        sa.Column("started", sa.Float(), nullable=False),
        sa.Column("ended", sa.Float(), nullable=False),
        sa.Column("steps", sa.JSON(), nullable=False),
        sa.PrimaryKeyConstraint("run_id"),
    )
    op.create_index("ix_activity_runs_ended", "activity_runs", ["ended"])


def downgrade() -> None:
    """Downgrade schema."""
    if "activity_runs" in _tables():
        op.drop_index("ix_activity_runs_ended", table_name="activity_runs")
        op.drop_table("activity_runs")
