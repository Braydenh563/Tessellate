"""merge: job schema version and space (w-general15, L-general-1631) with the agent-runs and audit-payload merge

Both lines are additive and touch different tables, so the merge is empty.

Revision ID: d4b7e1a9c3f2
Revises: c7e2a9d4f1b3, f2a8c4e6b1d3
Create Date: 2026-12-21

"""
from typing import Sequence, Union


# revision identifiers, used by Alembic (read by attribute name; see the baseline migration).
__all__ = ["revision", "down_revision", "branch_labels", "depends_on"]
revision: str = "d4b7e1a9c3f2"
down_revision: Union[str, Sequence[str], None] = ("c7e2a9d4f1b3", "f2a8c4e6b1d3")
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
