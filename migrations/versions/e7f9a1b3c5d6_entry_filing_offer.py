"""entries: filing_offer

Additive only (L-general-604): what filing offers beside the category and the tags (a title for a
title-less note, the notes it reads most like with a link type), kept as JSON with the note so the
card offers it after a restart. "" on every existing row: none had one.

Plain `ALTER TABLE`, not a batch: a batch copies `entries`, which drops the search index's triggers
on it (`search/index_store.py`).

Revision ID: e7f9a1b3c5d6
Revises: d4e6f8a0b2c4
Create Date: 2026-12-21

"""
from typing import Sequence, Union

from alembic import op


__all__ = ["revision", "down_revision", "branch_labels", "depends_on"]
revision: str = "e7f9a1b3c5d6"
down_revision: Union[str, Sequence[str], None] = "d4e6f8a0b2c4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _existing_columns(table: str) -> set:
    """`_add_missing_columns()` runs ahead of Alembic on every startup, so the column is usually there;
    an empty set when the table is not there at all (a partial database, tests/test_event_columns_migration.py)."""
    bind = op.get_bind()
    return {row[1] for row in bind.exec_driver_sql(f'PRAGMA table_info("{table}")')}


def upgrade() -> None:
    """Upgrade schema."""
    columns = _existing_columns("entries")
    if columns and "filing_offer" not in columns:
        op.get_bind().exec_driver_sql("ALTER TABLE entries ADD COLUMN filing_offer TEXT NOT NULL DEFAULT ''")


def downgrade() -> None:
    """Downgrade schema."""
    if "filing_offer" in _existing_columns("entries"):
        op.get_bind().exec_driver_sql("ALTER TABLE entries DROP COLUMN filing_offer")
