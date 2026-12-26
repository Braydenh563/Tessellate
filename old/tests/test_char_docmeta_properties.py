"""Characterisation of docmeta.properties (complexity seed L-world-class-916):
fences, the three value shapes, repeated and capped keys, and what a block list stops at."""

from __future__ import annotations

import pytest

from tessellate.core import docmeta


def _p(*lines):
    return docmeta.properties("\n".join(lines))


@pytest.mark.parametrize("text", [None, "", "no fence", "text\n---\na: b\n---", "--\na: b\n---", "---"])
def test_no_opening_fence_or_no_closing_one_is_nothing(text):
    assert docmeta.properties(text) == {}


def test_windows_line_endings_and_trailing_blanks_on_the_fence_are_fine():
    assert docmeta.properties("---  \r\nstatus: done\r\n---\t\r\nbody") == {"status": ["done"]}


def test_scalars_are_unquoted_and_inline_lists_split_on_commas():
    got = _p("---", 'title: "A: title"', "owner: 'sam'", "tags: [a, \"b c\", '', d ,]", "empty: []", "---")
    assert got == {"title": ["A: title"], "owner": ["sam"], "tags": ["a", "b c", "d"], "empty": []}


def test_a_block_list_reads_its_items_until_the_first_other_line():
    got = _p("---", "tags:", "  - one", "  -two", "- 'three'", "  - ", "after: x", "  - orphan", "---")
    assert got == {"tags": ["one", "two", "three"], "after": ["x"]}


def test_a_key_with_nothing_under_it_is_kept_empty_and_the_next_key_still_reads():
    assert _p("---", "status:", "next: y", "---") == {"status": [], "next": ["y"]}


def test_a_block_list_runs_to_the_closing_fence_but_not_past_it():
    assert _p("---", "tags:", "  - a", "---", "  - b") == {"tags": ["a"]}


def test_lines_that_are_not_key_value_are_skipped():
    assert _p("---", "just words", ": novalue", "-bad: x", "ok: 1", "---") == {"ok": ["1"]}


def test_a_repeated_key_takes_the_last_value():
    assert _p("---", "a: 1", "a: 2", "---") == {"a": ["2"]}


def test_values_are_capped_per_key():
    got = _p("---", "tags: [" + ",".join(f"v{i}" for i in range(60)) + "]", "---")
    assert got["tags"] == [f"v{i}" for i in range(docmeta.MAX_VALUES_PER_KEY)]


def test_new_keys_stop_at_the_cap_but_a_known_key_still_updates():
    body = [f"k{i}: 1" for i in range(docmeta.MAX_KEYS)]
    got = _p("---", *body, "extra: 1", "k0: 2", "---")
    assert len(got) == docmeta.MAX_KEYS and "extra" not in got and got["k0"] == ["1"]
    again = _p("---", *body[:-1], "k0: 2", f"k{docmeta.MAX_KEYS - 1}: 1", "---")
    assert again["k0"] == ["2"] and len(again) == docmeta.MAX_KEYS


def test_the_closing_fence_must_fall_within_the_search_window():
    inside = ["---", "a: 1", *["x"] * (docmeta.MAX_FENCE_LINES - 2), "---"]
    assert docmeta.properties("\n".join(inside)) == {"a": ["1"]}
    outside = ["---", "a: 1", *["x"] * (docmeta.MAX_FENCE_LINES - 1), "---"]
    assert docmeta.properties("\n".join(outside)) == {}
