"""jobs: schema_version and workspace_id (L-general-1631)

Additive only, and it joins the two heads the chain had (a7e3c9b5d1f2,
a1d5e8c3f7b2). `schema_version` is what wrote the row, so an older app refuses
a newer app's job rather than running it; `workspace_id` lets `/jobs` show one
space's work. Every existing row is version 1 in the main space, which is what
wrote and owned it.

Revision ID: b3f7d1a9c5e2
Revises: a7e3c9b5d1f2, a1d5e8c3f7b2
Create Date: 2026-12-20

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic. See the baseline migration for why
# __all__ names them.
__all__ = ["revision", "down_revision", "branch_labels", "depends_on"]
revision: str = "b3f7d1a9c5e2"
down_revision: Union[str, Sequence[str], None] = ("a7e3c9b5d1f2", "a1d5e8c3f7b2")
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _existing_columns() -> set:
    """`_add_missing_columns()` runs ahead of Alembic on every startup, so the
    columns are usually there already and a plain `add_column` would fail."""
    bind = op.get_bind()
    return {row[1] for row in bind.exec_driver_sql('PRAGMA table_info("jobs")')}


def upgrade() -> None:
    """Upgrade schema."""
    have = _existing_columns()
    with op.batch_alter_table("jobs", schema=None) as batch_op:
        if "schema_version" not in have:
            batch_op.add_column(sa.Column("schema_version", sa.Integer(), nullable=False, server_default="1"))
        if "workspace_id" not in have:
            batch_op.add_column(sa.Column("workspace_id", sa.String(), nullable=False, server_default="default"))
    if "workspace_id" not in have:
        op.create_index("ix_jobs_workspace_id", "jobs", ["workspace_id"])


def downgrade() -> None:
    """Downgrade schema."""
    have = _existing_columns()
    with op.batch_alter_table("jobs", schema=None) as batch_op:
        if "workspace_id" in have:
            batch_op.drop_index("ix_jobs_workspace_id")
            batch_op.drop_column("workspace_id")
        if "schema_version" in have:
            batch_op.drop_column("schema_version")
