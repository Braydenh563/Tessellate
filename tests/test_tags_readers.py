"""The five readers of a note's tags column share one parser; each keeps its own rule."""

from types import SimpleNamespace

from tessellate.ai import notebook_filters, skill_composer, slash_more, starter_acts
from tessellate.api import routes_graph

RAW = '[" Work ", "", "  ", 3, null]'


def _entry(tags, private=False):
    return SimpleNamespace(tags=tags, is_private=private)


def test_the_filters_strip_and_keep_case():
    assert notebook_filters._tags_of(RAW) == ["Work", "3", "None"]


def test_the_composer_and_the_slash_commands_strip_and_lower_case():
    assert skill_composer._tags_of(RAW) == slash_more._tags_of(RAW) == ["work", "3", "none"]


def test_the_tag_act_keeps_spaces_and_drops_only_empty_values():
    assert starter_acts._tags_of(_entry(RAW)) == [" Work ", "  ", "3"]


def test_the_graph_keeps_strings_and_numbers_and_hides_a_private_note():
    assert routes_graph._tags_of(_entry(RAW)) == [" Work ", "", "  ", "3"]
    assert routes_graph._tags_of(_entry(RAW, private=True)) == []


def test_a_damaged_column_reads_as_no_tags():
    for read in (notebook_filters._tags_of, skill_composer._tags_of, slash_more._tags_of):
        assert read("{") == read('{"a": 1}') == read("") == []
    assert starter_acts._tags_of(_entry("{")) == routes_graph._tags_of(_entry(None)) == []
