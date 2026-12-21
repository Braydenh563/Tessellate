"""audit_log: long payload strings stored compressed (L-general-1571, 1563)

`core/packed_payload.py` packs a new event's long strings on write and reads either form, so this only converts the
rows already there, in batches. A note's whole body sat in `created.after`, `edited.before` and `edited.after`: 8.5 MB
of a 27 MB scratch notebook. The file keeps its size until the next VACUUM (`autonomous._vacuum`). The downgrade
writes every row back as plain text, which is what an older build reads.

Revision ID: e6b3a9d1c4f8
Revises: c1f3a5e7b9d2
Create Date: 2026-12-21

"""
import json
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

from tessellate.core import packed_payload


# revision identifiers, used by Alembic. See the baseline migration for why __all__ names them.
__all__ = ["revision", "down_revision", "branch_labels", "depends_on"]
revision: str = "e6b3a9d1c4f8"
down_revision: Union[str, Sequence[str], None] = "c1f3a5e7b9d2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

BATCH = 500


def _convert(convert) -> None:  # noqa: ANN001
    bind = op.get_bind()
    if "audit_log" not in set(sa.inspect(bind).get_table_names()):
        return
    last = 0
    while True:
        rows = bind.execute(
            sa.text("SELECT id, payload FROM audit_log WHERE id > :last AND payload IS NOT NULL ORDER BY id LIMIT :n"),
            {"last": last, "n": BATCH},
        ).fetchall()
        if not rows:
            break
        changed = []
        for row_id, raw in rows:
            try:
                value = json.loads(raw)
            except (TypeError, ValueError):
                continue  # not JSON: left as it is
            new = json.dumps(convert(value))
            if new != raw:
                changed.append({"i": row_id, "p": new})
        if changed:
            bind.execute(sa.text("UPDATE audit_log SET payload = :p WHERE id = :i"), changed)
        last = rows[-1][0]


def upgrade() -> None:
    _convert(packed_payload.pack)


def downgrade() -> None:
    _convert(packed_payload.unpack)
