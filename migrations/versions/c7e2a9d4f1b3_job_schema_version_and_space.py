"""job_schema_version_and_space: who wrote a durable job, and whose it is (L-general-1631)

Additive only: `schema_version` (1 for every row an earlier app wrote) and a
nullable `workspace_id` (null: a notebook-wide job), with its index.

Revision ID: c7e2a9d4f1b3
Revises: c1f3a5e7b9d2
Create Date: 2026-12-21

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic. See the baseline migration for why
# __all__ names them.
__all__ = ["revision", "down_revision", "branch_labels", "depends_on"]
revision: str = "c7e2a9d4f1b3"
down_revision: Union[str, Sequence[str], None] = "c1f3a5e7b9d2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

INDEX = "ix_jobs_workspace_id"


def _existing_columns() -> set:
    """`create_all` and `_add_missing_columns` run ahead of Alembic on startup,
    so a plain `add_column` could fail with "duplicate column name"."""
    bind = op.get_bind()
    return {row[1] for row in bind.exec_driver_sql('PRAGMA table_info("jobs")')}


def _indexes() -> set:
    return {ix["name"] for ix in sa.inspect(op.get_bind()).get_indexes("jobs")}


def upgrade() -> None:
    """Upgrade schema."""
    have = _existing_columns()
    if not have:
        return
    columns = [
        sa.Column("schema_version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("workspace_id", sa.String(length=40), nullable=True),
    ]
    missing = [column for column in columns if column.name not in have]
    if missing:
        with op.batch_alter_table("jobs", schema=None) as batch_op:
            for column in missing:
                batch_op.add_column(column)
    if INDEX not in _indexes():
        op.create_index(INDEX, "jobs", ["workspace_id"])


def downgrade() -> None:
    """Downgrade schema."""
    have = _existing_columns()
    if not have:
        return
    if INDEX in _indexes():
        op.drop_index(INDEX, table_name="jobs")
    with op.batch_alter_table("jobs", schema=None) as batch_op:
        for name in ("workspace_id", "schema_version"):
            if name in have:
                batch_op.drop_column(name)
