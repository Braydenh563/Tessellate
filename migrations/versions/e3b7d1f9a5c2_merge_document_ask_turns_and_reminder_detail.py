"""merge: the document ask turns and the reminder detail heads

Joins the two heads two branches left (a1d5e8c3f7b2 and a7e3c9b5d1f2, both revising f6d9b2c4a8e1). No schema
change of its own.

Revision ID: e3b7d1f9a5c2
Revises: a1d5e8c3f7b2, a7e3c9b5d1f2
Create Date: 2026-12-20

"""
from typing import Sequence, Union


# revision identifiers, used by Alembic. See the baseline migration for why
# __all__ names them.
__all__ = ["revision", "down_revision", "branch_labels", "depends_on"]
revision: str = "e3b7d1f9a5c2"
down_revision: Union[str, Sequence[str], None] = ("a1d5e8c3f7b2", "a7e3c9b5d1f2")
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
