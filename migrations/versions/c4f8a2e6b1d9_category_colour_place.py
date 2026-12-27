"""categories: colour_place, the category's kept place on the ring of automatic colours

Additive only. Empty on every existing row; the category list fills it, oldest first.

Revision ID: c4f8a2e6b1d9
Revises: e7a1c4d9b2f5
Create Date: 2026-12-27

"""
from typing import Sequence, Union

from alembic import op

__all__ = ["revision", "down_revision", "branch_labels", "depends_on"]
revision: str = "c4f8a2e6b1d9"
down_revision: Union[str, Sequence[str], None] = "e7a1c4d9b2f5"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_ADDED = (("categories", "colour_place", "INTEGER"), ("entries", "binned_category", "VARCHAR(100)"), ("entries", "binned_place", "INTEGER"))


def _columns(table: str) -> set:
    """The guard of the other additive migrations: `_add_missing_columns()` runs first on startup."""
    return {row[1] for row in op.get_bind().exec_driver_sql(f'PRAGMA table_info("{table}")')}


def upgrade() -> None:
    """Upgrade schema."""
    for table, name, kind in _ADDED:
        columns = _columns(table)  # none: a database older than the table, which the app then makes whole
        if columns and name not in columns:  # plain SQL: a batch rebuild of `entries` breaks the search view
            op.get_bind().exec_driver_sql(f"ALTER TABLE {table} ADD COLUMN {name} {kind}")


def downgrade() -> None:
    """Downgrade schema."""
    for table, name, _kind in _ADDED:
        if name in _columns(table):
            op.get_bind().exec_driver_sql(f"ALTER TABLE {table} DROP COLUMN {name}")
