"""Source text: a credit and a licence are words in a file, which no behaviour shows.
The offline shelves say nothing with a hole in it, a damaged one is an empty one, and every data file has an origin written down (L-chat-8402, the second review)."""

from __future__ import annotations

import importlib.util
import json
import re
import struct
import zlib
from pathlib import Path

import pytest

from tessellate.core import shelf

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "src/tessellate/data"
CREDITS = (ROOT / "docs/THIRD_PARTY.md").read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def build():
    spec = importlib.util.spec_from_file_location("build_reference", ROOT / "scripts/build_reference.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def reference():
    return shelf.Shelf(DATA / "reference.shelf")


@pytest.mark.parametrize("hole", [
    "Some large males weigh over.", "It is long.", "Dolphins are from to long, but the largest dolphin can be up to long.", "The tree can reach a height of up to.",
    "Its area is.", "Mature sharks may grow up to in length and in weight.", "The word comes from the, meaning round.", "The team is also known as or.",
    "Its drainage basin has a surface of.", "\"\" is the ancient Greek word for \"pleasure\".",
])
def test_a_sentence_that_lost_its_figure_or_its_word_is_left_out(build, hole):
    assert build._sound(["It is a thing.", hole], "Thing") == ["It is a thing."]


@pytest.mark.parametrize("whole", [
    "It is the largest city people live in.", "Friends are people that can be looked up to and trusted.", "Axons are long, thin and tendril-like.", "It is 50 metres long.",
    "The two are about the same size as each other.", "He was the king of England from 1066 to 1087.",
])
def test_an_ordinary_sentence_stays(build, whole):
    assert build._sound(["It is a thing.", whole], "Thing") == ["It is a thing.", whole]


def test_no_article_on_the_shelf_has_one(build, reference):
    kept = {name: reference.get(name) for name in reference.places}
    assert len(kept) > 14000
    bad = [(name, text[:80]) for name, (title, text) in kept.items() if " ".join(build._sound(build._BREAK.split(text), title)) != text]
    assert not bad, bad[:5]
    assert "weigh over." not in kept["lion"][1] and "It is long." not in kept["seine"][1]


def test_who_holds_a_place_now_is_dated_or_left_out(reference):
    assert "November 2023" in reference.get("vladimir putin")[1]
    assert "Widodo" not in reference.get("indonesia")[1]


def _written(path: Path, index: object, blocks: bytes = b"") -> Path:
    packed = zlib.compress(json.dumps(index).encode())
    path.write_bytes(shelf.MAGIC + struct.pack(">I", len(packed)) + packed + blocks)
    return path


@pytest.mark.parametrize("index", [[], 3, None, "text", {}, {"about": {}, "ends": [1]}, {"about": 4, "ends": [1], "keys": ["a"]}, {"about": {}, "ends": None, "keys": ["a"]},
                                   {"about": {}, "ends": ["x"], "keys": ["a"]}, {"about": {}, "ends": [1], "keys": 7}])
def test_an_index_of_another_shape_is_an_empty_shelf(tmp_path, index):
    held = shelf.Shelf(_written(tmp_path / "x.shelf", index))
    assert not held.places and held.about == {} and "a" not in held and held.get("a") is None


@pytest.mark.parametrize("block", [b"", b"nothing packed", zlib.compress(b"4"), zlib.compress(b"{}"), zlib.compress(b"[]")])
def test_a_block_of_another_shape_holds_nothing(tmp_path, block):
    held = shelf.Shelf(_written(tmp_path / "x.shelf", {"about": {}, "ends": [len(block)], "keys": ["a"]}, block))
    assert "a" in held and held.get("a") is None


def test_every_data_file_has_its_origin_written_down():
    here = [p for folder in (DATA, ROOT / "src/tessellate/ai/data") for p in folder.iterdir() if p.is_file() and p.suffix not in (".py", ".pyc")]
    assert len(here) > 30
    assert not [p.name for p in here if not re.search(rf"[`/]{re.escape(p.name)}`", CREDITS)]


def test_the_word_table_ships_the_licence_it_came_under():
    text = (DATA / "likeness.LICENSE.txt").read_text(encoding="utf-8")
    assert "Copyright (c) 2024" in text and "Permission is hereby granted, free of charge" in text and 'THE SOFTWARE IS PROVIDED "AS IS"' in text
    assert '"*.txt"' in re.search(r'"tessellate\.data" = \[.*\]', (ROOT / "pyproject.toml").read_text(encoding="utf-8"))[0]


def test_what_the_answers_are_built_from_is_on_the_credits_page():
    names = {row["name"] for group in json.loads((ROOT / "frontend/credits.json").read_text(encoding="utf-8"))["groups"] for row in group["rows"]}
    assert {"WordNet", "Simple English Wikipedia", "Wikidata"} <= names and any("potion" in n for n in names)
