"""Characterisation of docview._extract_converted (complexity seed L-world-class-916):
the order conversion, the floor, the PDF checks, the vision reader and the final messages are tried in."""

from __future__ import annotations

import pytest

from tessellate.core import docview, parse_guard, pdfpages
from tessellate.entry import importer


@pytest.fixture()
def rig(monkeypatch, tmp_path):
    state = {"md": "", "markitdown": True, "pdfium": True, "pages": 1}
    monkeypatch.setattr(importer, "markitdown_available", lambda: state["markitdown"])
    monkeypatch.setattr(importer, "convert_to_markdown", lambda p: state["md"])
    monkeypatch.setattr(pdfpages, "available", lambda: state["pdfium"])
    monkeypatch.setattr(pdfpages, "page_count", lambda p: state["pages"])
    monkeypatch.setattr(docview, "docx_has_revisions", lambda p: False)

    def run(suffix=".pdf", vision=None):
        path = tmp_path / f"f{suffix}"
        path.write_bytes(b"x")
        return docview._extract_converted(path, suffix, vision)

    return state, run


def test_text_from_the_converter_is_markdown_and_clipped(rig, monkeypatch):
    state, run = rig
    state["md"] = "# Title\n\nbody"
    got = run(".pptx")
    assert (got.kind, got.source, got.text, got.truncated) == ("markdown", "converted", "# Title\n\nbody", False)
    monkeypatch.setattr(docview, "_clip", lambda text: ("cut", True))
    assert run(".pptx").truncated is True


def test_a_pdf_must_clear_the_floor_but_other_types_need_only_be_non_empty(rig):
    state, run = rig
    state["md"] = "x" * (docview.EMPTY_CONVERSION_CHARS - 1)
    assert run(".pdf").source == "converted" and run(".pdf").kind == "plain"
    assert run(".docx").kind == "markdown" and run(".pptx").kind == "markdown"
    state["md"] = "x" * docview.EMPTY_CONVERSION_CHARS
    assert run(".pdf").kind == "markdown"


def test_a_stopped_reader_says_why_and_reads_no_further(rig, monkeypatch):
    _, run = rig

    def stopped(path, suffix):
        raise parse_guard.ParseStopped("It took too long.")

    monkeypatch.setattr(docview, "_first_conversion", stopped)
    got = run(".pdf")
    assert (got.text, got.kind, got.source, got.message) == ("", "plain", "converted", "It took too long.")


def test_an_empty_docx_conversion_falls_back_to_reading_the_paragraphs(rig, monkeypatch):
    _, run = rig
    monkeypatch.setattr(docview, "docx_to_markdown", lambda p: "from the zip")
    assert run(".docx").text == "from the zip"


def test_a_pdf_that_will_not_open_is_not_called_a_scan(rig):
    state, run = rig
    state["pages"] = 0
    got = run(".pdf", vision=lambda p: pytest.fail("vision read a damaged file"))
    assert got.source == "converted" and got.message.startswith("This PDF couldn't be opened")


def test_the_page_count_is_not_asked_when_pdfium_is_missing(rig, monkeypatch):
    state, run = rig
    state["pdfium"] = False
    monkeypatch.setattr(pdfpages, "page_count", lambda p: pytest.fail("counted pages"))
    assert run(".pdf").extra == "pdfpages"


def test_a_scanned_pdf_is_read_by_the_vision_reader_and_clipped(rig):
    _, run = rig
    got = run(".pdf", vision=lambda p: "words on the page")
    assert (got.kind, got.source, got.text) == ("plain", "vision-ocr", "words on the page")


def test_a_vision_reader_that_fails_or_returns_blank_falls_through(rig):
    state, run = rig

    def boom(path):
        raise RuntimeError("model down")

    assert run(".pdf", vision=boom).message.startswith("There's no text in this file")
    assert run(".pdf", vision=lambda p: "  ").message.startswith("There's no text in this file")
    assert run(".pdf", vision=lambda p: None).source == "converted"


def test_only_a_pdf_uses_the_vision_reader(rig):
    _, run = rig
    got = run(".pptx", vision=lambda p: pytest.fail("vision read a deck"))
    assert got.source == "converted" and got.message.startswith("There's no text in this file")


def test_without_markitdown_the_install_hint_is_the_answer_for_a_blank_result(rig):
    state, run = rig
    state["markitdown"] = False
    got = run(".pptx")
    assert got.message == importer.INSTALL_HINT and got.extra == "documents"


def test_a_scanned_pdf_without_a_rasteriser_points_at_the_package(rig):
    state, run = rig
    state["pdfium"] = False
    got = run(".pdf")
    assert got.extra == "pdfpages" and "Read scanned PDFs" in got.message


def test_a_scanned_pdf_with_a_rasteriser_asks_for_a_model(rig):
    _, run = rig
    got = run(".pdf")
    assert got.extra in ("", None) and "Pick one in Settings, Models." in got.message
