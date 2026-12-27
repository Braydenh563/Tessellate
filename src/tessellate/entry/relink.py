"""Join up links older versions left waiting.

`manager_wiki.resolve_links_to` joined a `[[Name]]` written before its note only when it was written plainly. A
`[[Name|shown]]`, a `[[Name#part]]` and a shortened name stayed off the graph until the note holding them was saved again. This
reads the notes that hold one, once, and only ever adds. A plain `[[Name]]` is left alone: it was joined at the time, so one
with no link now is one a person took away.
"""

from __future__ import annotations

from collections.abc import Callable

from sqlalchemy import select

from tessellate.core import deps
from tessellate.core.database import Entry, impersonate_workspace
from tessellate.entry import manager_links, manager_text, manager_wiki

DONE_KEY = "links_joined_version"
VERSION = 1
CHUNK = 200


def _join(session, holder: Entry) -> int:
    made = 0
    for inner in dict.fromkeys(manager_text.WIKI_LINK.findall(holder.content or "")):
        name = manager_text.wiki_target(inner)
        target = manager_wiki.find_by_wiki_name(session, name) if name else None
        if target is None or (inner == name and manager_wiki.wiki_opening(target.content) == name.lower()):
            continue
        made += manager_links.create_link(session, holder, target, origin="wiki") is not None
    return made


def run(stopped: Callable[[], bool] = lambda: False) -> int:
    """How many links were joined. Stopped part way, it starts again at the next launch: a joined link is skipped."""
    config = deps.get_config()
    if (config.get_preference(DONE_KEY, 0) or 0) >= VERSION:
        return 0
    made = 0
    with deps.get_db().session() as session:
        with impersonate_workspace(session, "all"):
            spaces = session.scalars(select(Entry.workspace_id).distinct()).all()
        #: One space at a time, so a name is never answered by a note of another.
        for space in spaces:
            with impersonate_workspace(session, space):
                cursor = 0
                while rows := session.scalars(
                    select(Entry)
                    .where(Entry.id > cursor, Entry.is_deleted.is_(False), Entry.is_private.is_(False), Entry.content.contains("[["))
                    .order_by(Entry.id)
                    .limit(CHUNK)
                ).all():
                    cursor = rows[-1].id
                    for holder in rows:
                        if stopped():
                            return made
                        made += _join(session, holder)
    config.set_preference(DONE_KEY, VERSION)
    return made
