"""merge: photo marks (w-features) with the category icons merge

Both lines are additive and touch different tables, so the merge is empty.

Revision ID: f2a7c4e9b1d6
Revises: e6c1a3f8b2d4, d4b9c2e7a1f3
Create Date: 2026-12-21

"""
from typing import Sequence, Union


# revision identifiers, used by Alembic (read by attribute name; see the baseline migration).
__all__ = ["revision", "down_revision", "branch_labels", "depends_on"]
revision: str = "f2a7c4e9b1d6"
down_revision: Union[str, Sequence[str], None] = ("e6c1a3f8b2d4", "d4b9c2e7a1f3")
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
