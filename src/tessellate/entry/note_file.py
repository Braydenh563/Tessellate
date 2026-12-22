"""One note as the `.md` file an export writes: the whole-notebook zip and a single note's download share it."""

from __future__ import annotations

from collections.abc import Iterator

from sqlalchemy.orm import Session

from tessellate.core.database import Entry
from tessellate.entry import manager, manager_text
from tessellate.entry import properties as note_properties
from tessellate.repo import memberships


def markdown_files(session: Session, entries: list[Entry]) -> Iterator[tuple[Entry, str, str, str]]:
    """(note, category, words, file) for each note: YAML front matter carrying its metadata, the note's
    own properties block folded into the same one (KG4), then the words. One at a time: a whole
    notebook held as text at once is what the spooled board folder exists to avoid."""
    category_names = manager.bulk_category_names(session, entries)
    also_in, in_groups = memberships.also_in_bulk(session, entries), memberships.groups_bulk(session, [e.id for e in entries])
    for entry in entries:
        category = category_names.get(entry.category_id, manager.UNCATEGORISED)
        front = ["---", note_properties._line("category", category), f"created: {entry.created_at.isoformat()}"]
        tags = manager.entry_tags(entry)
        if tags:
            front.append(note_properties._line("tags", tags))
        if also_in.get(entry.id):
            front.append(note_properties._line("also-in", also_in[entry.id]))
        if in_groups.get(entry.id):
            front.append(note_properties._line("note-groups", in_groups[entry.id]))
        if entry.pinned:
            front.append("pinned: true")
        if entry.is_private:
            front.append("private: true")  # so importing it keeps it private
        words = manager_text.readable_content(entry)
        end = note_properties.block_end(words)
        if end:
            front.extend(line for line in words[:end].rstrip("\n").split("\n")[1:-1] if line.strip())
            words = words[end:].lstrip("\n")
        front.append("---")
        yield entry, category, words, "\n".join(front) + f"\n\n{words}\n"
