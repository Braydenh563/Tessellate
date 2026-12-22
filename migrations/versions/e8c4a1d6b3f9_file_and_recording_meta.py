"""attachments and recordings: tags, category_id, properties

Additive only (L-general-4609): a note's file and a recording are filed the way
a document and an upload are. "[]", null and "{}" on every existing row.

Revision ID: e8c4a1d6b3f9
Revises: d5e9a2b7c4f1
Create Date: 2026-12-22

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic. See the baseline migration for why
# __all__ names them.
__all__ = ["revision", "down_revision", "branch_labels", "depends_on"]
revision: str = "e8c4a1d6b3f9"
down_revision: Union[str, Sequence[str], None] = "d5e9a2b7c4f1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TABLES = ("attachments", "recordings")


def _existing_columns(table: str) -> set:
    """`_add_missing_columns()` in `core/database.py` runs ahead of Alembic on
    every startup, so the columns are usually there already; a plain
    `add_column` would then fail with "duplicate column name"."""
    bind = op.get_bind()
    return {row[1] for row in bind.exec_driver_sql(f'PRAGMA table_info("{table}")')}


def _drop_indexes_on(table: str, columns: tuple) -> None:
    """The app's own indexes (`core/database_indexes.py`, made on every start) that name a column about
    to be dropped: SQLite's batch rebuild recreates every index, and one on a missing column fails the
    whole downgrade half way (L-general-645)."""
    bind = op.get_bind()
    for row in bind.exec_driver_sql(f'PRAGMA index_list("{table}")').fetchall():
        name = row[1]
        named = {c[2] for c in bind.exec_driver_sql(f'PRAGMA index_info("{name}")')}
        if named & set(columns) and not name.startswith("sqlite_autoindex"):
            op.drop_index(name, table_name=table)


def upgrade() -> None:
    """Upgrade schema."""
    for table in TABLES:
        have = _existing_columns(table)
        if not have:
            continue  # no such table here: the app makes it whole, these columns in it, on its next start
        with op.batch_alter_table(table, schema=None) as batch_op:
            if "tags" not in have:
                batch_op.add_column(sa.Column("tags", sa.Text(), nullable=False, server_default="[]"))
            if "category_id" not in have:
                batch_op.add_column(sa.Column("category_id", sa.Integer(), nullable=True))
            if "properties" not in have:
                batch_op.add_column(sa.Column("properties", sa.Text(), nullable=False, server_default="{}"))


def downgrade() -> None:
    """Downgrade schema."""
    #: The app's `readings` view (core/readings.py, remade on every start) reads attachments, and
    #: SQLite's batch rebuild renames a table the view names: that fails with "no such table".
    op.execute("DROP VIEW IF EXISTS readings")
    for table in TABLES:
        have = _existing_columns(table)
        if not have:
            continue
        _drop_indexes_on(table, ("properties", "category_id", "tags"))
        with op.batch_alter_table(table, schema=None) as batch_op:
            for name in ("properties", "category_id", "tags"):
                if name in have:
                    batch_op.drop_column(name)
