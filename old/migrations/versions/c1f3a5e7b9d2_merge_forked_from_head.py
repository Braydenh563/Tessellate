"""merge: the chat's forked-from columns and b9c4e2f7a1d6

Joins the two heads two branches left (b7d2f4a9c1e3, forked chats; b9c4e2f7a1d6). No schema change of its own.

Revision ID: c1f3a5e7b9d2
Revises: b7d2f4a9c1e3, b9c4e2f7a1d6
Create Date: 2026-12-21

"""
from typing import Sequence, Union


# revision identifiers, used by Alembic. See the baseline migration for why
# __all__ names them.
__all__ = ["revision", "down_revision", "branch_labels", "depends_on"]
revision: str = "c1f3a5e7b9d2"
down_revision: Union[str, Sequence[str], None] = ("b7d2f4a9c1e3", "b9c4e2f7a1d6")
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
