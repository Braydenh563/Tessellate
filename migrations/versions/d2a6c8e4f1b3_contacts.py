"""contacts: the contact book, its interaction log and the notes an interaction links (L-general-747)

Additive only: three new tables, empty until a contact is made.

Revision ID: d2a6c8e4f1b3
Revises: c1f3a5e7b9d2
Create Date: 2026-12-21

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic. See the baseline migration for why
# __all__ names them.
__all__ = ["revision", "down_revision", "branch_labels", "depends_on"]
revision: str = "d2a6c8e4f1b3"
down_revision: Union[str, Sequence[str], None] = "c1f3a5e7b9d2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _tables() -> set:
    """`create_all()` runs ahead of Alembic on startup, so the tables are usually there already."""
    return set(sa.inspect(op.get_bind()).get_table_names())


def upgrade() -> None:
    """Upgrade schema."""
    have = _tables()
    if "contacts" not in have:
        op.create_table(
            "contacts",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("entity_id", sa.Integer(), nullable=True),
            sa.Column("name", sa.String(length=200), nullable=False),
            sa.Column("description", sa.Text(), nullable=False),
            sa.Column("details", sa.Text(), nullable=False),
            sa.Column("fields", sa.Text(), nullable=False),
            sa.Column("is_private", sa.Boolean(), nullable=False),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
            sa.Column("workspace_id", sa.String(), server_default="default", nullable=False),
            sa.ForeignKeyConstraint(["entity_id"], ["entities.id"], ondelete="SET NULL"),
            sa.PrimaryKeyConstraint("id"),
            sqlite_autoincrement=True,
        )
        op.create_index("ix_contacts_entity_id", "contacts", ["entity_id"])
        op.create_index("ix_contacts_workspace_id", "contacts", ["workspace_id"])
    if "contact_interactions" not in have:
        op.create_table(
            "contact_interactions",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("contact_id", sa.Integer(), nullable=False),
            sa.Column("at", sa.DateTime(), nullable=False),
            sa.Column("text", sa.Text(), nullable=False),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.ForeignKeyConstraint(["contact_id"], ["contacts.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_contact_interactions_contact_id", "contact_interactions", ["contact_id"])
    if "contact_notes" not in have:
        op.create_table(
            "contact_notes",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("interaction_id", sa.Integer(), nullable=False),
            sa.Column("entry_id", sa.Integer(), nullable=False),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.ForeignKeyConstraint(["interaction_id"], ["contact_interactions.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["entry_id"], ["entries.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_contact_notes_interaction_id", "contact_notes", ["interaction_id"])
        op.create_index("ix_contact_notes_entry_id", "contact_notes", ["entry_id"])


def downgrade() -> None:
    """Downgrade schema."""
    have = _tables()
    for table in ("contact_notes", "contact_interactions", "contacts"):
        if table in have:
            op.drop_table(table)
