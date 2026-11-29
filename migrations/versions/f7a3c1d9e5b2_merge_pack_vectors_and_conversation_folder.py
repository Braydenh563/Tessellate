"""merge: the two branches' heads

Joins c4f1a9e6d2b8 (float16 packed vectors, document parent) and e4c9a7b2d5f1
(document parent, conversation folder). No schema change of its own.

Revision ID: f7a3c1d9e5b2
Revises: c4f1a9e6d2b8, e4c9a7b2d5f1
Create Date: 2026-11-29

"""
from typing import Sequence, Union


# revision identifiers, used by Alembic. See the baseline migration for why
# __all__ names them.
__all__ = ["revision", "down_revision", "branch_labels", "depends_on"]
revision: str = "f7a3c1d9e5b2"
down_revision: Union[str, Sequence[str], None] = ("c4f1a9e6d2b8", "e4c9a7b2d5f1")
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
