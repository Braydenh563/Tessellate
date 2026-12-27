"""The count beside a note agrees with the graph's: things joined, not rows."""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text


def _joined(links: dict) -> int:
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    body = re.search(r"drawNotesRail\.joined = (function .*?\n\});\n", frontend_text("connections.js"), re.S).group(1)
    shown = sum(len(rows) for rows in links.values())
    script = f"console.log(({body})({json.dumps(links)}, {shown}))"
    return int(subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=30, check=True).stdout)


def test_two_notes_that_link_to_each_other_are_one() -> None:
    one, two, three = {"id": 1}, {"id": 2}, {"id": 3}
    assert _joined({"outgoing": [one, two], "incoming": [two, three]}) == 3


def test_offers_are_not_links() -> None:
    assert _joined({"outgoing": [{"id": 1}], "mentions": [{"id": 9}], "documents": [{"id": 1}]}) == 2


def _pairs(session) -> set[tuple[int, int]]:
    from sqlalchemy import select

    from tessellate.core.database import EntryLink

    return {(link.source_entry_id, link.target_entry_id) for link in session.scalars(select(EntryLink))}


@pytest.mark.parametrize("written", ["Epsilon travel", "Epsilon travel|the trip", "Epsilon travel#Packing", "epsilon"])
def test_a_link_written_first_joins_up_when_its_note_is_made(session, written) -> None:
    from tessellate.entry import manager_wiki
    from tessellate.entry.manager import create_entry

    first = create_entry(session, f"# Beta review\n\nSee [[{written}]].")
    assert manager_wiki.sync_wiki_links(session, first)
    made = create_entry(session, "# Epsilon travel\n\nTickets and bags.")
    assert manager_wiki.resolve_links_to(session, made) == 1
    assert _pairs(session) == {(first.id, made.id)}


def test_a_short_name_that_goes_somewhere_stays_there(session) -> None:
    from tessellate.entry import manager_wiki
    from tessellate.entry.manager import create_entry

    old = create_entry(session, "# Meeting on Monday\n\nThe budget.")
    first = create_entry(session, "# Plan\n\nSee [[Meeting]].")
    manager_wiki.sync_wiki_links(session, first)
    new = create_entry(session, "# Meeting on Tuesday\n\nThe roof.")
    assert manager_wiki.resolve_links_to(session, new) == 0
    assert _pairs(session) == {(first.id, old.id)}


def test_an_older_notebook_is_joined_once_and_a_link_taken_away_stays_away(session) -> None:
    from tessellate.core import deps
    from tessellate.entry import relink
    from tessellate.entry.manager import create_entry

    config = deps.get_config()
    config.set_preference(relink.DONE_KEY, 0)
    plain = create_entry(session, "# Alpha\n\nx")
    trip = create_entry(session, "# Epsilon travel\n\nTickets.")
    holder = create_entry(session, "# Beta\n\nSee [[Alpha]] and [[Epsilon travel|the trip]].")
    session.commit()
    assert relink.run() == 1
    assert _pairs(session) == {(holder.id, trip.id)}, plain.id
    assert relink.run() == 0
    assert config.get_preference(relink.DONE_KEY) == relink.VERSION
