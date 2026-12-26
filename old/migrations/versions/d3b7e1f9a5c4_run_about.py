"""job_run_log.about: what each kept run worked on, so its row can name and open it

Additive: one JSON column of `[kind, id]` pairs. The filing runs kept before it
wrote the note's number into their result ("note 110 filed in Errands with no
model"); that number becomes the pair and the sentence loses it.

Revision ID: d3b7e1f9a5c4
Revises: d1f6b9a3c5e8
Create Date: 2026-12-22

"""
import json
import re
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic. See the baseline migration for why
# __all__ names them.
__all__ = ["revision", "down_revision", "branch_labels", "depends_on"]
revision: str = "d3b7e1f9a5c4"
down_revision: Union[str, Sequence[str], None] = "d1f6b9a3c5e8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_OLD = re.compile(r"^note (\d+) (filed in .+?|moved to .+|re-read, category kept.*?)( by Atlas| by meaning| with no model)?$", re.S)


def _columns() -> set:
    inspector = sa.inspect(op.get_bind())
    if "job_run_log" not in inspector.get_table_names():
        return set()
    return {column["name"] for column in inspector.get_columns("job_run_log")}


def upgrade() -> None:
    """Upgrade schema."""
    columns = _columns()
    if columns and "about" not in columns:
        op.add_column("job_run_log", sa.Column("about", sa.JSON(), nullable=False, server_default="[]"))
    if not columns:
        return
    bind = op.get_bind()
    kept = bind.execute(sa.text("SELECT run_id, detail FROM job_run_log WHERE detail LIKE 'note %'")).all()
    for run_id, detail in kept:
        old = _OLD.match(detail)
        if old is None:
            continue
        said = old[2][0].upper() + old[2][1:] + (f",{old[3]}" if old[3] else "")
        bind.execute(
            sa.text("UPDATE job_run_log SET about = :about, detail = :detail WHERE run_id = :run_id"),
            {"about": json.dumps([["note", int(old[1])]]), "detail": said, "run_id": run_id},
        )


def downgrade() -> None:
    """Downgrade schema."""
    if "about" in _columns():
        with op.batch_alter_table("job_run_log") as table:
            table.drop_column("about")
