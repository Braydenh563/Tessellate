"""Characterisation of skills.verify_spec (complexity seed L-world-class-916):
the canonical form and each refusal, with its exact message."""

from __future__ import annotations

import pytest

from tessellate.ai import skills

TOOLS = {"count_notes", "other"}


def _spec(block, known=TOOLS, declared=("count_notes",)):
    return skills.verify_spec({"verify": block}, known, list(declared))


@pytest.mark.parametrize("raw", [{}, {"verify": None}, {"verify": {}}, {"verify": "x"}, {"verify": []}])
def test_no_usable_block_is_none(raw):
    assert skills.verify_spec(raw, TOOLS, []) is None


def test_the_canonical_form_with_a_field_and_whole_number_checks():
    got = _spec({"tool": " count_notes ", "field": " total ", "expect": {"min": "2", "max": 5.0, "equals": 3}})
    assert got == {"tool": "count_notes", "field": "total", "expect": {"min": 2, "max": 5, "equals": 3}}


def test_unchanged_is_a_boolean_and_a_blank_field_is_none():
    got = _spec({"tool": "count_notes", "field": "  ", "expect": {"unchanged": 1}})
    assert got == {"tool": "count_notes", "field": None, "expect": {"unchanged": True}}
    assert _spec({"tool": "count_notes", "expect": {"unchanged": 0}})["expect"] == {"unchanged": False}


def test_arguments_are_kept_when_given():
    got = _spec({"tool": "count_notes", "expect": {"min": 1}, "args": {"category": "Work"}})
    assert got["args"] == {"category": "Work"}


def test_a_missing_tool_is_refused():
    for block in ({"expect": {"min": 1}}, {"tool": "  ", "expect": {"min": 1}}, {"tool": None, "expect": {"min": 1}}):
        with pytest.raises(skills.SkillError) as caught:
            _spec(block)
        assert str(caught.value) == "A verify block needs a tool to read the answer from."


def test_an_unknown_tool_is_refused_only_when_the_registry_is_given():
    with pytest.raises(skills.SkillError) as caught:
        _spec({"tool": "nope", "expect": {"min": 1}}, declared=())
    assert str(caught.value) == "There is no tool called “nope” to verify with."
    assert _spec({"tool": "nope", "expect": {"min": 1}}, known=None, declared=())["tool"] == "nope"


def test_a_tool_the_skill_does_not_declare_is_refused_only_when_it_declares_some():
    with pytest.raises(skills.SkillError) as caught:
        _spec({"tool": "other", "expect": {"min": 1}})
    assert str(caught.value) == (
        "This skill verifies with “other”, which it does not declare in its tools."
    )
    assert _spec({"tool": "other", "expect": {"min": 1}}, declared=())["tool"] == "other"


@pytest.mark.parametrize("expect", [None, {}, [], "min", 3])
def test_a_missing_expect_is_refused(expect):
    with pytest.raises(skills.SkillError) as caught:
        _spec({"tool": "count_notes", "expect": expect})
    assert str(caught.value) == 'A verify block needs an expect, for example {"min": 1}.'


def test_unknown_predicates_are_listed_sorted_with_the_valid_ones():
    with pytest.raises(skills.SkillError) as caught:
        _spec({"tool": "count_notes", "expect": {"zeta": 1, "alpha": 2, "min": 1}})
    assert str(caught.value) == (
        "A verify block can't expect “alpha”, “zeta”. Use one of min, max, equals, unchanged."
    )


@pytest.mark.parametrize("value", ["many", None, [1], {"a": 1}])
def test_a_non_number_is_refused_naming_the_predicate(value):
    with pytest.raises(skills.SkillError) as caught:
        _spec({"tool": "count_notes", "expect": {"max": value}})
    assert str(caught.value) == "“max” in a verify block wants a whole number."
