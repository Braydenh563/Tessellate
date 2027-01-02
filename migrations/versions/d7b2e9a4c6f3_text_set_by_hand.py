"""attachments and media_uploads: text_set_at, when a person last wrote the file's text by hand

Additive only. Empty on every existing row: nobody can say of an older text who wrote it.

Revision ID: d7b2e9a4c6f3
Revises: c4f8a2e6b1d9
Create Date: 2027-01-02

"""
from typing import Sequence, Union

from alembic import op

__all__ = ["revision", "down_revision", "branch_labels", "depends_on"]
revision: str = "d7b2e9a4c6f3"
down_revision: Union[str, Sequence[str], None] = "c4f8a2e6b1d9"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_ADDED = (("attachments", "text_set_at", "DATETIME"), ("media_uploads", "text_set_at", "DATETIME"))


def _columns(table: str) -> set:
    """The guard of the other additive migrations: `_add_missing_columns()` runs first on startup."""
    return {row[1] for row in op.get_bind().exec_driver_sql(f'PRAGMA table_info("{table}")')}


def upgrade() -> None:
    """Upgrade schema."""
    for table, name, kind in _ADDED:
        columns = _columns(table)  # none: a database older than the table, which the app then makes whole
        if columns and name not in columns:  # plain SQL: a batch rebuild of `entries` is not needed for one empty column
            op.get_bind().exec_driver_sql(f"ALTER TABLE {table} ADD COLUMN {name} {kind}")


def downgrade() -> None:
    """Downgrade schema."""
    for table, name, _kind in _ADDED:
        if name in _columns(table):
            op.get_bind().exec_driver_sql(f"ALTER TABLE {table} DROP COLUMN {name}")
