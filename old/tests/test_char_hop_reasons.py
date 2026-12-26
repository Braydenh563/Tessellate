"""Characterisation of routes_graph._hop_reasons (complexity seed L-world-class-916):
what is handed to relations.explain_pair (facts, neighbours, entity mentions) and which hops are explained."""

from __future__ import annotations

import json
from types import SimpleNamespace as NS

from tessellate.ai import relations
from tessellate.api import routes_graph as rg
from tessellate.api import routes_graph_paths as rgp  # _hop_reasons moved with the paths router (L-world-class-914)


def _entry(content, tags=(), private=False):
    return NS(content=content, tags=json.dumps(list(tags)), is_private=private)


def _index(entries, edges=None):
    steps = {a: {b: NS(kind=kind) for b, kind in others.items()} for a, others in (edges or {}).items()}
    return NS(entries=entries, edges=steps)


def _rig(monkeypatch, entities=(), mentions=()):
    seen = {}

    def explain(a, b, notes, neighbours, entity_notes):
        seen["notes"], seen["neighbours"], seen["entity_notes"] = notes, neighbours, entity_notes
        return [f"{a}-{b}"]

    monkeypatch.setattr(relations, "explain_pair", explain)
    monkeypatch.setattr(rg.graph_layers, "entity_ids_in", lambda s, wanted: seen.setdefault("wanted", set(wanted)) and list(entities))
    monkeypatch.setattr(rg.graph_layers, "entity_name_mentions", lambda s, ids: list(mentions))
    return seen


def test_no_readable_end_answers_empty_without_touching_the_database(monkeypatch):
    seen = _rig(monkeypatch)
    index = _index({1: _entry("a", private=True), 2: _entry("b", private=True)})
    assert rgp._hop_reasons(None, index, [(1, 2), (3, 4)]) == {}
    assert "wanted" not in seen


def test_a_hop_with_a_private_or_unknown_end_is_left_out(monkeypatch):
    _rig(monkeypatch)
    index = _index({1: _entry("a"), 2: _entry("b"), 3: _entry("c", private=True)})
    assert rgp._hop_reasons(None, index, [(1, 2), (2, 3), (1, 9)]) == {(1, 2): ["1-2"]}


def test_note_facts_carry_a_clipped_label_lowercase_tags_and_a_default_name(monkeypatch):
    seen = _rig(monkeypatch)
    index = _index({1: _entry("# Heading line\nbody", ["Alpha", "BETA"]), 2: _entry("", []), 3: _entry("x", private=True)})
    rgp._hop_reasons(None, index, [(1, 2)])
    assert set(seen["notes"]) == {1, 2}
    assert seen["notes"][1] == relations.NoteFacts(label="Heading line", tags=frozenset({"alpha", "beta"}))
    assert seen["notes"][2].label == "Untitled note"


def test_only_link_and_thread_edges_are_neighbours(monkeypatch):
    seen = _rig(monkeypatch)
    index = _index(
        {1: _entry("a"), 2: _entry("b"), 3: _entry("c"), 4: _entry("d")},
        {1: {2: "link", 3: "tag", 4: "thread"}, 2: {1: "link"}, 3: {1: "tag"}},
    )
    rgp._hop_reasons(None, index, [(1, 2)])
    assert seen["neighbours"] == {1: {2, 4}, 2: {1}}


def test_entity_mentions_are_grouped_by_stripped_name_and_asked_for_the_wanted_notes(monkeypatch):
    seen = _rig(monkeypatch, entities=[7], mentions=[(" Ada ", 1), ("Ada", 2), (None, 3), ("", 4)])
    index = _index({1: _entry("a"), 2: _entry("b"), 5: _entry("e", private=True)})
    rgp._hop_reasons(None, index, [(1, 2), (5, 1)])
    assert seen["wanted"] == {1, 2}
    assert seen["entity_notes"] == {"Ada": {1, 2}, "": {3, 4}}


def test_no_entities_means_no_mention_lookup(monkeypatch):
    seen = _rig(monkeypatch, entities=[], mentions=[("Ada", 1)])
    rgp._hop_reasons(None, _index({1: _entry("a"), 2: _entry("b")}), [(1, 2)])
    assert seen["entity_notes"] == {}
