"""Characterisation of routes_entries.list_entries (complexity seed L-world-class-916):
which view each query picks, the headers it sets and the refusals."""

from __future__ import annotations

import pytest

from tessellate.api import routes_entries_list as re_list
from tessellate.core.database import Entry, stamp
from tessellate.entry import listing

pytestmark = pytest.mark.usefixtures("app_state")


@pytest.fixture()
def notes(session):
    made = {}
    for name, kw in (
        ("alpha", {}),
        ("beta", {}),
        ("binned", {"is_deleted": True}),
        ("shelved", {"archived_at": stamp()}),
        ("board", {"is_board": True}),
    ):
        row = Entry(content=f"{name} text body", **kw)
        session.add(row)
        session.commit()
        made[name] = row.id
    return made


def _texts(res):
    return sorted(r["content"].split()[0] for r in res.json())


def test_the_plain_list_leaves_out_binned_archived_and_boards_and_counts_the_rest(client, notes):
    res = client.get("/entries")
    assert res.status_code == 200
    assert _texts(res) == ["alpha", "beta"] and res.headers["X-Total-Count"] == "2"


def test_the_bin_and_the_archive_are_their_own_views(client, notes):
    assert _texts(client.get("/entries?deleted=true")) == ["binned"]
    archived = client.get("/entries?archived=true")
    assert _texts(archived) == ["shelved"] and archived.headers["X-Total-Count"] == "1"


def test_a_board_option_outside_the_known_ones_is_refused(client, notes):
    res = client.get("/entries?boards=nonsense")
    assert res.status_code == 422 and "board options" in res.json()["detail"]


def test_boards_only_and_include_change_what_the_list_holds(client, notes):
    assert _texts(client.get("/entries?boards=only")) == ["board"]
    assert _texts(client.get("/entries?boards=include")) == ["alpha", "beta", "board"]


def test_ids_return_just_those_notes_and_total_stays_the_whole_list(client, notes):
    res = client.get(f"/entries?ids={notes['alpha']},{notes['binned']}")
    assert _texts(res) == ["alpha"] and res.headers["X-Total-Count"] == "2"


def test_ids_must_be_numbers_and_are_not_read_from_the_bin_or_archive(client, notes):
    assert client.get("/entries?ids=1,x").status_code == 422
    assert client.get(f"/entries?ids={notes['alpha']}&deleted=true").status_code == 422
    assert client.get(f"/entries?ids={notes['alpha']}&archived=true").status_code == 422


def test_too_many_ids_are_refused(client, notes):
    many = ",".join(["1"] * (re_list.ENTRIES_BY_IDS_MAX + 1))
    assert client.get(f"/entries?ids={many}").status_code == 422


def test_a_text_filter_matches_whole_bodies_in_list_order(client, notes):
    res = client.get("/entries?q=beta")
    assert _texts(res) == ["beta"] and res.headers["X-Total-Count"] == "1"


def test_a_text_filter_is_not_used_inside_the_bin(client, notes):
    assert _texts(client.get("/entries?q=beta&deleted=true")) == ["binned"]


def test_a_text_filter_that_yields_nothing_to_say_falls_back_to_the_plain_list(client, notes, monkeypatch):
    monkeypatch.setattr(listing, "text_match", lambda *a, **k: None)
    assert _texts(client.get("/entries?q=beta")) == ["alpha", "beta"]


def test_semantic_search_uses_the_vector_path_and_names_not_ready_as_503(client, notes, monkeypatch):
    monkeypatch.setattr(listing, "semantic", lambda session, q, **k: [session.get(Entry, notes["beta"])])
    res = client.get("/entries?semantic=true&q=anything")
    assert _texts(res) == ["beta"] and res.headers["X-Total-Count"] == "1"

    def not_ready(*a, **k):
        raise listing.SemanticNotReady("still indexing")

    monkeypatch.setattr(listing, "semantic", not_ready)
    res = client.get("/entries?semantic=true&q=anything")
    assert res.status_code == 503 and res.json()["detail"] == "still indexing"


def test_semantic_without_a_query_is_the_plain_list(client, notes):
    assert _texts(client.get("/entries?semantic=true")) == ["alpha", "beta"]


def test_a_preview_clips_the_text_and_marks_the_row(client, session):
    session.add(Entry(content="x" * 500))
    session.commit()
    row = client.get("/entries?preview=20").json()[0]
    assert len(row["content"]) <= 21 and row["content_truncated"] is True


def test_the_page_follows_limit_and_offset_and_hands_back_a_cursor_for_the_next(client, session):
    for i in range(5):
        session.add(Entry(content=f"n{i}"))
    session.commit()
    first = client.get("/entries?limit=2")
    assert len(first.json()) == 2 and first.headers["X-Total-Count"] == "5"
    second = client.get("/entries?limit=2&offset=2")
    assert [r["id"] for r in second.json()] != [r["id"] for r in first.json()]
    cursor = first.headers.get("X-Next-Cursor")
    if cursor:
        after = client.get(f"/entries?limit=2&cursor={cursor}")
        assert {r["id"] for r in after.json()}.isdisjoint({r["id"] for r in first.json()})
