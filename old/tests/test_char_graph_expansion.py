"""Characterisation of search_manager.graph_expansion (complexity seed L-world-class-916):
the two hops, their limits, which notes are never pulled in and what each answer dict holds."""

from __future__ import annotations

import pytest

from tessellate.core.database import Entry, EntryLink
from tessellate.search import search_manager as sm

pytestmark = pytest.mark.usefixtures("app_state")


@pytest.fixture()
def make(session):
    def note(text, **kw):
        row = Entry(content=text, **kw)
        session.add(row)
        session.commit()
        return row

    def link(a, b, reason=None):
        session.add(EntryLink(source_entry_id=a.id, target_entry_id=b.id, reason=reason))
        session.commit()

    return note, link


def test_no_matches_is_three_empty_answers(session):
    assert sm.graph_expansion(session, []) == ([], {}, {})


def test_a_match_with_no_links_expands_to_nothing(session, make):
    note, _ = make
    assert sm.graph_expansion(session, [note("alone")]) == ([], {}, {})


def test_a_direct_link_is_hop_one_and_carries_its_reason(session, make):
    note, link = make
    a, b = note("a"), note("b")
    link(a, b, "same project")
    found, reasons, hops = sm.graph_expansion(session, [a])
    assert [e.id for e in found] == [b.id]
    assert reasons == {b.id: "same project"} and hops == {b.id: 1}


def test_a_link_to_a_link_is_hop_two_and_its_reason_is_kept(session, make):
    note, link = make
    a, b, c = note("a"), note("b"), note("c")
    link(a, b)
    link(b, c, "follow on")
    found, reasons, hops = sm.graph_expansion(session, [a])
    assert [e.id for e in found] == [b.id, c.id]
    assert hops == {b.id: 1, c.id: 2} and reasons == {c.id: "follow on"}


def test_notes_already_matched_are_not_neighbours(session, make):
    note, link = make
    a, b = note("a"), note("b")
    link(a, b)
    found, _, hops = sm.graph_expansion(session, [a, b])
    assert found == [] and hops == {}


def test_private_deleted_and_board_neighbours_are_dropped_after_the_walk(session, make):
    note, link = make
    a = note("a")
    for kw in ({"is_private": True}, {"is_deleted": True}, {"is_board": True}):
        link(a, note("x", **kw))
    keep = note("keep")
    link(a, keep)
    found, _, hops = sm.graph_expansion(session, [a])
    assert [e.id for e in found] == [keep.id] and hops == {keep.id: 1}


def test_hop_one_is_cut_to_the_limit_and_hop_two_to_its_own(session, make):
    note, link = make
    a = note("a")
    firsts = [note(f"f{i}") for i in range(5)]
    for f in firsts:
        link(a, f)
    seconds = [note(f"s{i}") for i in range(5)]
    for s in seconds:
        link(firsts[0], s)
    found, _, hops = sm.graph_expansion(session, [a], limit=2)
    assert sorted(hops.values()).count(1) == 2
    assert sorted(hops.values()).count(2) <= sm.GRAPH_EXPANSION_HOP2_LIMIT
    assert [hops[e.id] for e in found] == sorted(hops.values())


def test_only_the_first_seeds_are_walked(session, make):
    note, link = make
    seeds = [note(f"m{i}") for i in range(sm.GRAPH_EXPANSION_SEEDS + 1)]
    far = note("far")
    link(seeds[-1], far)
    found, _, _ = sm.graph_expansion(session, seeds)
    assert found == []


def test_a_reply_and_a_parent_count_as_neighbours_without_a_reason(session, make):
    note, _ = make
    parent = note("parent")
    mid = note("mid", parent_id=parent.id)
    reply = note("reply", parent_id=mid.id)
    found, reasons, hops = sm.graph_expansion(session, [mid])
    assert {e.id for e in found} == {parent.id, reply.id} and reasons == {}
    assert set(hops.values()) == {1}


def test_a_second_hop_never_repeats_a_first_hop_note(session, make):
    note, link = make
    a, b, c = note("a"), note("b"), note("c")
    link(a, b)
    link(a, c)
    link(b, c)
    found, _, hops = sm.graph_expansion(session, [a])
    assert sorted(e.id for e in found) == sorted([b.id, c.id]) and set(hops.values()) == {1}
