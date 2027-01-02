"""Characterisation of ocr.extract_regions (complexity seed L-world-class-916):
the engine choice, grouping into blocks, the numbers each region carries and the empty cases."""

from __future__ import annotations

from pathlib import Path

import pytest

from tessellate.core import ocr
from tests.test_ocr_regions import _install_fake, _rows

pytestmark = pytest.mark.usefixtures("app_state")


def _regions(monkeypatch, words):
    _install_fake(monkeypatch, _rows(words))
    return ocr.extract_regions(Path("x.png"))


def test_the_answer_names_the_image_size_and_the_engine(monkeypatch):
    got = _regions(monkeypatch, [("Hi", 90, 1, 1, 1, 0, 0, 10, 10)])
    assert (got["width"], got["height"], got["source"]) == (200, 100, "tesseract")


def test_no_usable_word_is_an_answer_with_no_regions_not_none(monkeypatch):
    got = _regions(monkeypatch, [("", 90, 1, 1, 1, 0, 0, 10, 10), ("  ", 90, 1, 1, 1, 0, 0, 10, 10)])
    assert got["regions"] == []


def test_a_confidence_that_is_not_a_number_skips_the_word_and_the_threshold_is_inclusive(monkeypatch):
    got = _regions(monkeypatch, [
        ("ok", ocr.REGION_MIN_CONFIDENCE, 1, 1, 1, 0, 0, 10, 10),
        ("bad", "n/a", 1, 1, 1, 12, 0, 10, 10),
        ("none", None, 1, 1, 1, 24, 0, 10, 10),
        ("low", ocr.REGION_MIN_CONFIDENCE - 1, 1, 1, 1, 36, 0, 10, 10),
    ])
    assert [r["text"] for r in got["regions"]] == ["ok"]


def test_regions_are_ordered_by_page_then_block_whatever_the_word_order(monkeypatch):
    got = _regions(monkeypatch, [
        ("c", 90, 2, 1, 1, 0, 0, 10, 10),
        ("b", 90, 1, 2, 1, 0, 0, 10, 10),
        ("a", 90, 1, 1, 1, 0, 0, 10, 10),
    ])
    assert [r["text"] for r in got["regions"]] == ["a", "b", "c"]


def test_a_block_box_is_the_union_of_its_words_and_confidence_their_mean(monkeypatch):
    got = _regions(monkeypatch, [
        ("one", 80, 1, 1, 1, 20, 30, 20, 10),
        ("two", 91, 1, 1, 2, 60, 50, 40, 10),
    ])
    region = got["regions"][0]
    assert region["box"] == {"x": 0.1, "y": 0.3, "w": 0.4, "h": 0.3}
    assert region["confidence"] == 85.5 and region["text"] == "one\ntwo"
    assert [w["text"] for w in region["words"]] == ["one", "two"]
    assert region["words"][1] == {"text": "two", "x": 0.3, "y": 0.5, "w": 0.2, "h": 0.1, "confidence": 91.0}


def test_a_block_much_taller_than_the_page_median_is_a_heading_and_equal_ones_are_text(monkeypatch):
    got = _regions(monkeypatch, [
        ("Title", 90, 1, 1, 1, 0, 0, 40, 30),
        ("body", 90, 1, 2, 1, 0, 40, 40, 10),
        ("more", 90, 1, 3, 1, 0, 60, 40, 10),
        ("text", 90, 1, 4, 1, 0, 80, 40, 10),
    ])
    assert [r["kind"] for r in got["regions"]] == ["heading", "text", "text", "text"]
    got = _regions(monkeypatch, [("a", 90, 1, 1, 1, 0, 0, 40, 10), ("b", 90, 1, 2, 1, 0, 20, 40, 10)])
    assert [r["kind"] for r in got["regions"]] == ["text", "text"]


def test_a_picture_with_no_size_is_none(monkeypatch):
    _install_fake(monkeypatch, _rows([("Hi", 90, 1, 1, 1, 0, 0, 10, 10)]))
    monkeypatch.setattr("tests.test_ocr_regions._FakeImage.size", (0, 0))
    assert ocr.extract_regions(Path("x.png")) is None


def test_the_rapidocr_engine_is_used_when_picked_and_none_when_chosen_but_not_picked(monkeypatch):
    monkeypatch.setattr(ocr, "engine", lambda choice="": "rapidocr")
    monkeypatch.setattr(ocr.ocr_rapid, "regions", lambda path: {"source": "rapidocr"})
    assert ocr.extract_regions(Path("x.png"), "rapidocr") == {"source": "rapidocr"}
    # Why changed: a named engine that is missing is "" from `engine`, never the other one's name.
    monkeypatch.setattr(ocr, "engine", lambda choice="": "" if choice == "rapidocr" else "tesseract")
    assert ocr.extract_regions(Path("x.png"), "rapidocr") is None


def test_a_missing_binary_or_package_is_none(monkeypatch):
    """None is nothing installed, [] is a page with no text; the workspace says which."""
    monkeypatch.setattr(ocr, "tesseract_available", lambda: False)
    assert ocr.extract_regions(Path("x.png")) is None
