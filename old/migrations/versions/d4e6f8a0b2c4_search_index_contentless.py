"""search index keeps no second copy of note text (L-general-1564)

`search_index` becomes a contentless FTS5 table (where SQLite has contentless
deletes) beside an ordinary `search_docs` side table and a `search_rows` view
that reads a row back as it was; a note's body is read from `entries.content`
instead of being stored again. The conversion lives in `search/index_store.py`
so startup and this migration share it. A database whose index the app has not
made yet has nothing to convert. Downgrade puts the single full-content table
back, row for row.

Revision ID: d4e6f8a0b2c4
Revises: c1f3a5e7b9d2
Create Date: 2026-12-21

"""
from typing import Sequence, Union

from alembic import op

from tessellate.search import index_store


# revision identifiers, used by Alembic. See the baseline migration for why
# __all__ names them.
__all__ = ["revision", "down_revision", "branch_labels", "depends_on"]
revision: str = "d4e6f8a0b2c4"
down_revision: Union[str, Sequence[str], None] = "c1f3a5e7b9d2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    index_store.convert(op.get_bind())


def downgrade() -> None:
    index_store.revert(op.get_bind())
