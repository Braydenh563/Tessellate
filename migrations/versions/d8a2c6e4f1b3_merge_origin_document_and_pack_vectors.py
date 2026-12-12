"""merge: the note's origin document and the packed-vectors merge

Joins the two heads two branches left (c4f1a9e6d2b8, and c7e1a3b5d9f2 which revises e4c9a7b2d5f1). No schema
change of its own.

Revision ID: d8a2c6e4f1b3
Revises: c4f1a9e6d2b8, c7e1a3b5d9f2
Create Date: 2026-12-05

"""
from typing import Sequence, Union


# revision identifiers, used by Alembic. See the baseline migration for why
# __all__ names them.
__all__ = ["revision", "down_revision", "branch_labels", "depends_on"]
revision: str = "d8a2c6e4f1b3"
down_revision: Union[str, Sequence[str], None] = ("c4f1a9e6d2b8", "c7e1a3b5d9f2")
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
