"""L-general-2210: the graph projection and the duplicates scan are rebuilt after a write, not on the visit after it,
and a duplicate group sends at most `GROUP_ENTRIES_MAX` notes."""

from __future__ import annotations

import pytest

from tessellate.api import remarks_warm
from tessellate.entry import graph_cache
from tessellate.entry import duplicates, manager


@pytest.fixture(autouse=True)
def quick(monkeypatch):
    monkeypatch.setattr(remarks_warm, "WARM_QUIET", 0.05)
    remarks_warm.MEMO.clear()
    remarks_warm._scheduled_for.clear()
    duplicates.GROUPS_MEMO.clear()
    graph_cache.slots.pop("projection", None)


def test_duplicates_scan_is_rebuilt_after_a_write(client, session, monkeypatch):
    calls = []
    real = duplicates.find_duplicates
    monkeypatch.setattr(duplicates, "find_duplicates", lambda *a, **k: (calls.append(1), real(*a, **k))[1])
    duplicates.GROUPS_MEMO.clear()  # the unlock's Tidy count shares the scan: this is about the one after a write
    assert client.get("/duplicates").status_code == 200
    assert len(calls) == 1
    manager.create_entry(session, "# Tea\n\nA note written after the scan.\n")
    session.commit()
    remarks_warm.settle()
    assert len(calls) == 2, "the write scheduled a rebuild"
    client.get("/duplicates")
    assert len(calls) == 2, "the next visit read the memo"


def test_nothing_is_built_for_a_view_never_opened(client, session, monkeypatch):
    calls = []
    real = duplicates.find_duplicates
    monkeypatch.setattr(duplicates, "find_duplicates", lambda *a, **k: (calls.append(1), real(*a, **k))[1])
    manager.create_entry(session, "# Quiet\n\nbody\n")
    session.commit()
    remarks_warm.settle()
    assert calls == []


def test_a_group_sends_a_capped_list_and_its_real_count(client, session):
    for n in range(duplicates.GROUP_ENTRIES_MAX + 10):
        manager.create_entry(session, "The boiler service is booked for Friday morning at nine.")
    session.commit()
    groups = client.get("/duplicates").json()["groups"]
    assert groups and groups[0]["count"] == duplicates.GROUP_ENTRIES_MAX + 10
    assert len(groups[0]["entries"]) == duplicates.GROUP_ENTRIES_MAX
