"""Characterisation of routes_map_suggest._candidates (complexity seed L-world-class-916): which found notes
become branch candidates (not on the map, not the map's own note, a real match, a live public ordinary note, a
new title), how the title and body are cut, and the cap. Search and the repo reads are stand-ins."""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from tessellate.api import routes_map_suggest as rms
from tessellate.search import engine


def _hit(ref, kind="note", bm25=1.0, cosine=0.0):
    return SimpleNamespace(kind=kind, ref_id=ref, scores={"bm25": bm25, "cosine": cosine})


def _entry(eid, content, **flags):
    base = {"id": eid, "content": content, "is_deleted": False, "is_private": False, "is_board": False}
    return SimpleNamespace(**{**base, **flags})


@pytest.fixture()
def run(monkeypatch):
    def go(hits, entries, on_map=(), skip=frozenset(), board_id=100, search_raises=False):
        def search(db, query, limit, kinds):
            if search_raises:
                raise RuntimeError("index rebuilding")
            return hits

        monkeypatch.setattr(engine, "search", search)
        objs = [SimpleNamespace(data=json.dumps({"ref_id": r})) for r in on_map]
        objs += [SimpleNamespace(data="not json"), SimpleNamespace(data=None), SimpleNamespace(data="{}")]
        monkeypatch.setattr(rms.whiteboard_repo, "board_objects", lambda db, bid: objs)
        monkeypatch.setattr(rms.whiteboard_repo, "entry", lambda db, ref: entries.get(ref))
        return rms._candidates(None, board_id, "kiln", set(skip))

    return go


def test_a_good_hit_becomes_title_and_body(run):
    entries = {1: _entry(1, "Kiln firing\nfirst the bisque then the glaze")}
    [(entry, title, body)] = run([_hit(1)], entries)
    assert entry.id == 1 and title == "Kiln firing" and body == "first the bisque then the glaze"


def test_a_failed_search_suggests_nothing(run):
    assert run([_hit(1)], {1: _entry(1, "x")}, search_raises=True) == []


def test_notes_already_on_the_map_or_the_maps_own_note_or_other_kinds_are_skipped(run):
    entries = {i: _entry(i, f"Topic {i} here") for i in (1, 2, 3, 4)}
    hits = [_hit(1), _hit(2), _hit(100), _hit(3, kind="document"), _hit(4)]
    out = run(hits, entries, on_map=(1,))
    assert [e.id for e, _, _ in out] == [2, 4]


def test_a_weak_match_needs_meaning_or_keywords(run, monkeypatch):
    monkeypatch.setattr(rms, "MIN_MEANING", 0.5)
    entries = {i: _entry(i, f"Topic {i} here") for i in (1, 2, 3)}
    hits = [_hit(1, bm25=0, cosine=0.4), _hit(2, bm25=0, cosine=0.6), _hit(3, bm25=2, cosine=0)]
    assert [e.id for e, _, _ in run(hits, entries)] == [2, 3]


def test_missing_binned_private_and_board_notes_are_skipped(run):
    entries = {
        1: _entry(1, "Gone", is_deleted=True),
        2: _entry(2, "Secret", is_private=True),
        3: _entry(3, "A board", is_board=True),
        4: _entry(4, "Fine note"),
    }
    assert [e.id for e, _, _ in run([_hit(1), _hit(2), _hit(3), _hit(5), _hit(4)], entries)] == [4]


def test_a_title_already_on_the_map_is_skipped_in_any_case(run):
    entries = {1: _entry(1, "Kiln Firing\nbody"), 2: _entry(2, "Glaze notes\nbody")}
    out = run([_hit(1), _hit(2)], entries, skip={"kiln firing"})
    assert [t for _, t, _ in out] == ["Glaze notes"]


def test_the_title_and_body_are_cut_and_the_list_is_capped(run, monkeypatch):
    monkeypatch.setattr(rms, "CANDIDATES", 2)
    monkeypatch.setattr(rms, "NOTE_CHARS", 10)
    long_first = "T" * 150
    entries = {i: _entry(i, f"{long_first}\n{'word ' * 20}") for i in (1, 2, 3)}
    out = run([_hit(1), _hit(2), _hit(3)], entries)
    assert len(out) == 2
    _, title, body = out[0]
    assert len(title) == 100 and len(body) <= 10
