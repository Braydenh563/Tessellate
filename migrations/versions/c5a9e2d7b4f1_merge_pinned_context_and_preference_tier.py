"""merge: the pinned-context chain and the preference-tier head

Joins the two heads two branches left (b9d4f1a7c3e5 on the pinned-context chain, e3b7d1f9a5c2 on the
document ask turns chain). No schema change of its own.

Revision ID: c5a9e2d7b4f1
Revises: b9d4f1a7c3e5, e3b7d1f9a5c2
Create Date: 2026-12-20

"""
from typing import Sequence, Union


# revision identifiers, used by Alembic. See the baseline migration for why
# __all__ names them.
__all__ = ["revision", "down_revision", "branch_labels", "depends_on"]
revision: str = "c5a9e2d7b4f1"
down_revision: Union[str, Sequence[str], None] = ("b9d4f1a7c3e5", "e3b7d1f9a5c2")
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
