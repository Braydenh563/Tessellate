"""scrub_private_tool_details: no note words in the audit log for a private note's tool calls (L-general-646)

Data only: an AI tool call logged `<tool> <its arguments>`, so an `edit_note` left the note's new text in a clear
column. Rows whose note is private, or in a private space, now read `<tool> (private note)`. The old rows keep no
payload, so the note is read from the arguments in the text (`note_id`, `note_ids`, `ids`); the text is often cut
mid-JSON, so it is matched, not parsed. Safe to run twice: a scrubbed row has no arguments left to match.

Revision ID: e5c8a3f7b2d4
Revises: d4b7e2a9c6f1
Create Date: 2026-12-19

"""
import re
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


__all__ = ["revision", "down_revision", "branch_labels", "depends_on"]
revision: str = "e5c8a3f7b2d4"
down_revision: Union[str, Sequence[str], None] = "d4b7e2a9c6f1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_KEYS = re.compile(r'"(?:note_id|other_note_id|note_ids|other_note_ids|ids)":\s*(\[[^\]]*\]?|\d+)')


def _ids(detail: str) -> set[int]:
    found: set[int] = set()
    for match in _KEYS.finditer(detail):
        found.update(int(n) for n in re.findall(r"\d+", match.group(1)))
    return found


def upgrade() -> None:
    """Upgrade schema."""
    bind = op.get_bind()
    tables = set(sa.inspect(bind).get_table_names())
    if not {"audit_log", "entries"} <= tables:
        return
    sealed = {
        row[0]
        for row in bind.execute(
            sa.text(
                "SELECT e.id FROM entries e WHERE e.is_private = 1 OR e.workspace_id IN "
                "(SELECT id FROM spaces WHERE is_private = 1)"
                if "spaces" in tables
                else "SELECT id FROM entries WHERE is_private = 1"
            )
        )
    }
    if not sealed:
        return
    rows = bind.execute(
        sa.text("SELECT id, detail FROM audit_log WHERE action = 'ai_tool' AND detail LIKE '% {%'")
    ).fetchall()
    for row_id, detail in rows:
        if isinstance(detail, str) and _ids(detail) & sealed:
            tool = detail.split(" ", 1)[0]
            bind.execute(sa.text("UPDATE audit_log SET detail = :d WHERE id = :i"), {"d": f"{tool} (private note)", "i": row_id})


def downgrade() -> None:
    """Nothing to restore: the words were a copy that should not have existed."""
