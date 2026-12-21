"""merge: agent runs kept across reload and packed audit payloads, two additive branches

w-chat12 (activity_runs, a8d2c6e4f1b3) and w-general13 (packed audit payloads,
e6b3a9d1c4f8) met at the hub merge (2026-12-21), leaving two heads, which the
app refuses. Neither touches the other's table, so the merge is empty.

Revision ID: f2a8c4e6b1d3
Revises: a8d2c6e4f1b3, e6b3a9d1c4f8
Create Date: 2026-12-21

"""
from typing import Sequence, Union


# revision identifiers, used by Alembic (read by attribute name; see the baseline migration).
__all__ = ["revision", "down_revision", "branch_labels", "depends_on"]
revision: str = "f2a8c4e6b1d3"
down_revision: Union[str, Sequence[str], None] = ("a8d2c6e4f1b3", "e6b3a9d1c4f8")
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
