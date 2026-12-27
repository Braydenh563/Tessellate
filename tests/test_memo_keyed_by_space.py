"""An answer kept in memory is kept for the space it was read in: another space with the same writes must not get it."""

from __future__ import annotations

import threading
from datetime import datetime, timezone

import pytest

from tessellate.ai import personal, stats_book
from tessellate.api import chat_loaders, chat_pool, remarks_warm, routes_entries_relations, routes_tidy
from tessellate.core import deps, text_memo
from tessellate.core.database import Entry
from tessellate.entry import duplicates, tidy
from tessellate.repo import tags as tags_repo
from tests._clock import SUITE_NOW, pin_clock

NOW = datetime(2026, 12, 21, 9, tzinfo=timezone.utc)


@pytest.fixture()
def spaces(client, monkeypatch):
    """Two sessions over one notebook: twin notes in the default space, one other note in "Two"."""
    pin_clock(monkeypatch, SUITE_NOW)
    two = client.post("/spaces", json={"name": "Two"}).json()["id"]
    twin = "The boiler service is booked for Friday morning at nine."
    for _ in range(2):
        client.post("/entries", json={"content": twin, "tags": ["home"]}, headers={"X-Workspace-ID": "default"})
    client.post("/entries", json={"content": "Plant the garlic.", "tags": ["garden"]}, headers={"X-Workspace-ID": two})
    with deps.get_db().session() as here, deps.get_db().session() as there:
        here.info["workspace_id"], there.info["workspace_id"] = "default", two
        yield here, there


READERS = {
    "statistics": (lambda s: stats_book.book(s, SUITE_NOW).all("notes"), len),
    "personal notes": (personal.notes_of, len),
    "chat pool": (chat_loaders._notes, len),
    "duplicate groups": (lambda s: duplicates.kept_duplicates(s, 0.8), lambda g: len(g) + 1),
    "duplicates count": (tidy._count_duplicates, lambda n: n + 1),
    "tidy summary": (routes_tidy._summary, lambda found: 1 + next(r["count"] for r in found["reviews"] if r["key"] == "duplicates")),
}


@pytest.mark.parametrize("name", READERS)
def test_another_space_does_not_read_the_first_ones_answer(spaces, name):
    read, size = READERS[name]
    here, there = spaces
    assert size(read(here)) == 2
    assert size(read(there)) == 1


def test_tag_counts_and_remarks_are_kept_per_space(spaces, monkeypatch):
    here, there = spaces
    monkeypatch.setattr(tags_repo, "writes", lambda model: 1)
    assert set(tags_repo.counts(here)) == {"home"} and set(tags_repo.counts(there)) == {"garden"}
    assert remarks_warm.memo_key(here, NOW) != remarks_warm.memo_key(there, NOW)


def test_the_abbreviations_are_the_spaces_own_and_go_with_a_lock(spaces, monkeypatch):
    here, there = spaces
    here.add(Entry(content="Cloud Computing (CC) is on Monday.", workspace_id="default"))
    here.commit()
    #: The same count of writes, notes and edits in both: only the space tells them apart.
    monkeypatch.setattr(chat_pool.chat_pool_repo, "glossary_key", lambda _session: (1, None))
    assert chat_pool._glossary(here) == {"CC": "Cloud Computing"}
    assert chat_pool._glossary(there) == {}
    chat_pool._glossary(here)
    text_memo.forget()
    assert not chat_pool._GLOSSARY["terms"]


def test_a_private_space_shut_since_is_another_reading(spaces):
    here, _there = spaces
    before = remarks_warm.memo_key(here, NOW)
    here.info["sealed_workspaces"] = ["secret"]
    assert remarks_warm.memo_key(here, NOW) != before


def test_the_rebuild_after_a_write_reads_the_space_that_asked(client, spaces, monkeypatch):
    """The worker's own session named no space, so it built over every one of them, private ones too."""
    from tessellate.api import remarks_proactive

    here, there = spaces
    seen = []
    monkeypatch.setattr(remarks_proactive, "build", lambda session, day, now: seen.append(dict(session.info)) or [])
    monkeypatch.setattr(remarks_warm, "WARM_QUIET", 0.01)
    remarks_warm.MEMO.clear()
    here.info["sealed_workspaces"] = ["secret"]
    remarks_warm.found_for(here, NOW)
    worker = threading.Thread(target=remarks_warm._warm)  # its own thread: it marks the one it runs on
    worker.start()
    worker.join(10)
    remarks_warm.MEMO.clear()
    assert seen[1]["workspace_id"] == "default" and list(seen[1]["sealed_workspaces"]) == ["secret"]


def test_link_suggestions_are_kept_per_space(spaces, monkeypatch):
    monkeypatch.setattr(routes_entries_relations, "_link_suggestions", lambda s: [s.info["workspace_id"]])
    monkeypatch.setitem(routes_entries_relations._link_cache, "key", None)
    here, there = spaces
    assert routes_entries_relations.link_suggestions(here) == ["default"]
    assert routes_entries_relations.link_suggestions(there) == [there.info["workspace_id"]]
