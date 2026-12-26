"""scrub_private_excerpts: no note words in the audit log for a private note (L-general-609)

Data only: removes `excerpt` from the payload of audit rows whose note is
private. A move between categories wrote the note's first words there and
sealing the note left them in the clear.

Revision ID: d4b7e2a9c6f1
Revises: c3a8f1e5d290
Create Date: 2026-12-19

"""
import json
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


__all__ = ["revision", "down_revision", "branch_labels", "depends_on"]
revision: str = "d4b7e2a9c6f1"
down_revision: Union[str, Sequence[str], None] = "c3a8f1e5d290"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    bind = op.get_bind()
    tables = set(sa.inspect(bind).get_table_names())
    if not {"audit_log", "entries"} <= tables:
        return
    rows = bind.execute(
        sa.text(
            "SELECT a.id, a.payload FROM audit_log a JOIN entries e ON e.id = a.entity_id "
            "WHERE a.entity_type = 'entry' AND e.is_private = 1 AND a.payload LIKE '%\"excerpt\"%'"
        )
    ).fetchall()
    for row_id, raw in rows:
        try:
            payload = json.loads(raw) if isinstance(raw, str) else raw
        except ValueError:
            continue
        if not isinstance(payload, dict) or "excerpt" not in payload:
            continue
        payload.pop("excerpt")
        bind.execute(sa.text("UPDATE audit_log SET payload = :p WHERE id = :i"), {"p": json.dumps(payload), "i": row_id})


def downgrade() -> None:
    """Nothing to restore: the words were a copy that should not have existed."""
