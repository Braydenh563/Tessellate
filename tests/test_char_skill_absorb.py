"""Characterisation of skill_runner._absorb (complexity seed L-world-class-916): one tool event folded into the
run's structured state. A pure function, so every branch is driven with plain dicts."""

from __future__ import annotations

import json

from tessellate.ai import skill_runner as sr
from tessellate.ai import skill_state


def _fold(event, state=None):
    state = {} if state is None else state
    sr._absorb(state, event)
    return state


def test_a_non_tool_event_changes_nothing():
    assert _fold({"type": "token", "touched": [{"id": 1}], "ok": True, "tool": "x"}) == {}


def test_touched_ids_split_into_notes_and_documents_and_junk_is_skipped():
    state = _fold(
        {"type": "tool", "touched": [{"id": 1}, {"id": 2, "kind": "document"}, {"id": "3"}, 4, {"id": 1}, {"id": 5, "kind": "note"}]}
    )
    assert state == {"note_ids": [1, 5], "document_ids": [2]}


def test_tags_come_from_the_tag_arguments_strings_and_lists_stripped():
    keys = skill_state._tag_arguments({"tool": "add_tags"})
    first = next(k for k in keys if k != "new")
    state = _fold({"type": "tool", "tool": "x", "arguments": {first: [" a ", "", 3, "b", "a"]}})
    # A tag named again moves to the end: `_remember` keeps newest last (owner's eval, 2026-11-29).
    assert state["tags"] == ["b", "a"]
    assert _fold({"type": "tool", "arguments": {first: "solo", "other": "no"}})["tags"] == ["solo"]
    assert "tags" not in _fold({"type": "tool", "arguments": {first: None}})
    assert "tags" not in _fold({"type": "tool", "arguments": "not a dict"})


def test_new_is_a_tag_only_for_a_tag_tool():
    assert _fold({"type": "tool", "tool": "rename_tag", "arguments": {"new": "fresh"}})["tags"] == ["fresh"]
    assert "tags" not in _fold({"type": "tool", "tool": "search_notes", "arguments": {"new": "fresh"}})


def test_a_failed_call_records_no_last_tool_and_no_ledger():
    state = _fold({"type": "tool", "ok": False, "tool": "t", "seen": [1], "result_summary": "x", "touched": [{"id": 9}]})
    assert state == {"note_ids": [9]}


def test_seen_ids_are_a_deduplicated_list_capped_and_json_safe():
    state = {"seen_ids": [7]}
    event = {"type": "tool", "ok": True, "seen": [7, 8, "x", 8, 9]}
    sr._absorb(state, event)
    assert state["seen_ids"] == [7, 8, 9]
    json.dumps(state)
    state = {}
    sr._absorb(state, {"type": "tool", "ok": True, "seen": list(range(skill_state.MAX_SEEN_TRACKED + 10))})
    assert len(state["seen_ids"]) == skill_state.MAX_SEEN_TRACKED


def test_last_tool_and_a_clipped_summary():
    state = _fold({"type": "tool", "ok": True, "tool": "list_notes", "result_summary": "s" * (skill_state.STATE_RESULT_CHARS + 20)})
    assert state["last_tool"] == "list_notes" and state["last_tool_result"] == "s" * skill_state.STATE_RESULT_CHARS
    state = _fold({"type": "tool", "ok": True, "result_summary": "   "})
    assert state == {"seen_ids": []}
