"""merge: the reminder's event columns, its detail columns and a1d5e8c3f7b2

Joins the three heads three branches left (a1d5e8c3f7b2, a3e5c7d9b1f4 and a7e3c9b5d1f2). No schema change of
its own.

Revision ID: b9c4e2f7a1d6
Revises: a1d5e8c3f7b2, a3e5c7d9b1f4, a7e3c9b5d1f2
Create Date: 2026-12-20

"""
from typing import Sequence, Union


# revision identifiers, used by Alembic. See the baseline migration for why
# __all__ names them.
__all__ = ["revision", "down_revision", "branch_labels", "depends_on"]
revision: str = "b9c4e2f7a1d6"
down_revision: Union[str, Sequence[str], None] = ("a1d5e8c3f7b2", "a3e5c7d9b1f4", "a7e3c9b5d1f2")
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
