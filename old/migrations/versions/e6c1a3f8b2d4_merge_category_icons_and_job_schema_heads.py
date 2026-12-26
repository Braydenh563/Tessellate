"""merge: category icons (w-icons, L-ui-modernisation-1379) with the job schema merge

Both lines are additive and touch different tables, so the merge is empty.

Revision ID: e6c1a3f8b2d4
Revises: b4d8f1a6c3e9, d4b7e1a9c3f2
Create Date: 2026-12-21

"""
from typing import Sequence, Union


# revision identifiers, used by Alembic (read by attribute name; see the baseline migration).
__all__ = ["revision", "down_revision", "branch_labels", "depends_on"]
revision: str = "e6c1a3f8b2d4"
down_revision: Union[str, Sequence[str], None] = ("b4d8f1a6c3e9", "d4b7e1a9c3f2")
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
