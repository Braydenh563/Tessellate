"""Audit b2: three common slips passed the writing check ("to late", "Less people", "between you
and I"). Run through the page's own pipeline with the real Harper worker, as test_grammar_classes_1026 does."""
import json
import shutil

import pytest

from tests.test_grammar_classes_1026 import _run

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node is not available")

WRONG = [
    ("But it is to late now.", "to"),
    ("There is to much to do.", "to"),
    ("Less people came this year.", "Less"),
    ("We had less meetings in June.", "less"),
    ("That is between you and I.", "I"),
    ("Between her and I, the plan is weak.", "I"),
]
RIGHT = [
    "I sent it to many people.",
    "The key is to latch the gate.",
    "She went to late shows all winter.",
    "Use less flour and more water.",
    "I couldn't care less people think so.",
    "That is between you and me.",
    "The choice is between him and I will not make it.",
    "The path between the shed and I block is muddy.",
]


def test_the_three_slips_are_caught_and_their_neighbours_are_not(tmp_path):
    fixture = tmp_path / "slips.json"
    fixture.write_text(json.dumps({
        "clean": [{"tag": "slips", "text": text} for text in RIGHT],
        "planted": [{"text": text, "expect": expect} for text, expect in WRONG],
    }), encoding="utf-8")
    got = _run(fixture)
    missed = [item["text"] for item, (_, word) in zip(got["planted"], WRONG, strict=True)
              if not any(f["text"] == word for f in item["findings"])]
    assert not missed
    wrong = [(item["text"], item["findings"]) for item in got["clean"] if item["findings"]]
    assert not wrong


def test_a_tables_padding_is_not_a_double_space(tmp_path):
    """Audit b2: an empty cell, or a cell padded to line up, read as two spaces between words."""
    fixture = tmp_path / "cells.json"
    fixture.write_text(json.dumps({
        "clean": [{"tag": "table", "text": "| Item  | Cost |\n| ----- | ---- |\n| Tiles |      |\n| Grout |  40  |"}],
        "planted": [{"text": "Two  spaces here.", "expect": "  "}],
    }), encoding="utf-8")
    got = _run(fixture)
    assert got["clean"][0]["findings"] == []
    assert [f["rule"] for f in got["planted"][0]["findings"]] == ["double-space"]
