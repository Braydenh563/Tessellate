"""media_uploads and attachments: date taken, GPS, rating and flag

Additive only (L-general-727): EXIF date taken and position read on upload, and the owner's rating (0 to 5) and flag. Null or zero on every existing row, which is what each of them is: unknown and unmarked.

Revision ID: d4b9c2e7a1f3
Revises: d2a6c8e4f1b3
Create Date: 2026-12-21

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic. See the baseline migration for why
# __all__ names them.
__all__ = ["revision", "down_revision", "branch_labels", "depends_on"]
revision: str = "d4b9c2e7a1f3"
down_revision: Union[str, Sequence[str], None] = "d2a6c8e4f1b3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TABLES = ("media_uploads", "attachments")


def _columns() -> list:
    return [
        sa.Column("date_taken", sa.DateTime(), nullable=True),
        sa.Column("gps_lat", sa.Float(), nullable=True),
        sa.Column("gps_lon", sa.Float(), nullable=True),
        sa.Column("rating", sa.Integer(), nullable=True, server_default="0"),
        sa.Column("flagged", sa.Boolean(), nullable=True, server_default="0"),
    ]


def _existing(table: str) -> set:
    """`_add_missing_columns()` in `core/database.py` runs ahead of Alembic on every startup, so the columns are usually there already."""
    bind = op.get_bind()
    return {row[1] for row in bind.exec_driver_sql(f'PRAGMA table_info("{table}")')}


def upgrade() -> None:
    """Upgrade schema."""
    for table in TABLES:
        have = _existing(table)
        if not have:  # a partial database without the table (tests/test_event_columns_migration.py)
            continue
        with op.batch_alter_table(table, schema=None) as batch_op:
            for column in _columns():
                if column.name not in have:
                    batch_op.add_column(column)


def downgrade() -> None:
    """Downgrade schema."""
    #: The app's `readings` view (core/readings.py, remade on every start) reads media_uploads, and
    #: SQLite's batch rebuild renames a table the view names: that fails with "no such table".
    op.execute("DROP VIEW IF EXISTS readings")
    for table in TABLES:
        have = _existing(table)
        if not have:
            continue
        with op.batch_alter_table(table, schema=None) as batch_op:
            for column in _columns():
                if column.name in have:
                    batch_op.drop_column(column.name)
