"""A word corrected in the OCR workspace is kept, with its boxes, and can be put back.

Before this a correction typed into a section changed only the page on screen: closing the workspace lost it.
"""

from __future__ import annotations

import pytest

from tessellate.core import ocr, pdfpages
from tests.test_ocr_edit import _engine_ready, _upload


def _words(*pairs):
    return [{"text": t, "x": 0.1 * i, "y": 0.1, "w": 0.08, "h": 0.02, "confidence": c} for i, (t, c) in enumerate(pairs)]


PAGE = {
    "width": 10,
    "height": 10,
    "source": "tesseract",
    "regions": [
        {"index": 0, "kind": "heading", "text": "Tlmber store", "confidence": 60.0,
         "box": {"x": 0, "y": 0, "w": 1, "h": 0.2}, "words": _words(("Tlmber", 41.0), ("store", 95.0))},
        {"index": 1, "kind": "text", "text": "second block", "confidence": 90.0,
         "box": {"x": 0, "y": 0.3, "w": 1, "h": 0.2}, "words": _words(("second", 90.0), ("block", 91.0))},
    ],
}


@pytest.fixture
def read_image(monkeypatch, client):
    _engine_ready(monkeypatch)
    monkeypatch.setattr(ocr, "extract_regions", lambda path: PAGE)
    media_id = _upload(client)
    client.get(f"/media/{media_id}/ocr-regions")
    return media_id


@pytest.fixture
def read_pdf(monkeypatch, client):
    _engine_ready(monkeypatch)
    monkeypatch.setattr(ocr, "extract_regions", lambda path: PAGE)
    monkeypatch.setattr(pdfpages, "available", lambda: True)
    monkeypatch.setattr(pdfpages, "page_count", lambda path: 3)
    monkeypatch.setattr(pdfpages, "render_page", lambda path, index, *a, **k: b"png")
    response = client.post("/media/upload", files={"file": ("papers.pdf", b"%PDF-1.4 x", "application/pdf")}, data={"direct": "false"})
    assert response.status_code == 200, response.text
    return response.json()["id"]


def test_each_word_says_how_sure_the_reader_was(read_image, client):
    words = client.get(f"/media/{read_image}/ocr-regions").json()["regions"][0]["words"]
    assert [w["confidence"] for w in words] == [41.0, 95.0]


def test_the_readers_own_boxes_carry_each_words_confidence():
    data = {
        "text": ["Tlmber", "store"], "conf": ["41", "95"], "page_num": [1, 1], "block_num": [1, 1], "line_num": [1, 1],
        "left": [0, 50], "top": [0, 0], "width": [40, 40], "height": [10, 10],
    }
    blocks, heights = ocr._group_blocks(data, 1.0, 100, 100)
    region = ocr._regions_from_blocks(blocks, heights, 100, 100)[0]
    assert [w["confidence"] for w in region["words"]] == [41.0, 95.0]


def test_a_corrected_section_is_kept_with_its_box_and_its_neighbours(read_image, client):
    out = client.put(f"/media/{read_image}/ocr-correction", json={"page": 0, "sections": [{"index": 0, "text": "Timber store"}]})
    assert out.status_code == 200, out.text
    again = client.get(f"/media/{read_image}/ocr-regions").json()
    assert again["source"] == "tesseract"
    assert [r["text"] for r in again["regions"]] == ["Timber store", "second block"]
    assert again["regions"][0]["box"] is not None and again["regions"][0]["words"]
    assert again["regions"][0]["original"] == "Tlmber store" and again["regions"][1]["original"] is None
    #: The file's own text is what search, copy elsewhere and the lightbox read.
    row = client.get(f"/media/{read_image}/ocr-regions").json()["readings"][0]
    assert row["text"] == "Timber store\n\nsecond block"


def test_putting_the_readers_words_back_is_no_longer_an_edit(read_image, client):
    url = f"/media/{read_image}/ocr-correction"
    client.put(url, json={"page": 0, "sections": [{"index": 0, "text": "Timber store"}]})
    client.put(url, json={"page": 0, "sections": [{"index": 0, "text": "Timber stores"}]})
    back = client.put(url, json={"page": 0, "sections": [{"index": 0, "text": "Tlmber store"}]}).json()
    assert back["regions"][0]["original"] is None


def test_a_section_that_is_not_there_is_refused_and_nothing_is_written(read_image, client):
    out = client.put(f"/media/{read_image}/ocr-correction", json={"page": 0, "sections": [{"index": 9, "text": "x"}]})
    assert out.status_code == 409
    assert "read again" in out.json()["detail"].lower()
    assert client.get(f"/media/{read_image}/ocr-regions").json()["regions"][0]["text"] == "Tlmber store"


def test_a_pdf_pages_sections_are_kept_on_that_page_only(read_pdf, client):
    for page in (0, 1):
        client.get(f"/media/{read_pdf}/ocr-regions?page={page}")
    out = client.put(f"/media/{read_pdf}/ocr-correction", json={"page": 1, "sections": [{"index": 0, "text": "Timber store"}]})
    assert out.status_code == 200, out.text
    assert client.get(f"/media/{read_pdf}/ocr-regions?page=1").json()["regions"][0]["text"] == "Timber store"
    assert client.get(f"/media/{read_pdf}/ocr-regions?page=0").json()["regions"][0]["text"] == "Tlmber store"
    pages = {p["page"]: p for p in client.get(f"/media/{read_pdf}/page-reads").json()["pages"]}
    assert pages[1]["text"] == "Timber store\n\nsecond block"


def test_a_whole_pages_text_can_be_corrected_and_wins_over_the_reader(read_pdf, client):
    from tessellate.api import routes_files as rf

    rf._remember_page_read(("upload", read_pdf), rf.OcrPageReadOut(page=2, text="modle words", model="m"), "vision")
    url = f"/media/{read_pdf}/ocr-correction"
    out = client.put(url, json={"page": 2, "text": "model words"})
    assert out.status_code == 200, out.text
    assert out.json()["source"] == "edited-vision" and out.json()["original"] == "modle words"
    #: `auto` on is the case that used to bring the local reader's words back over the correction.
    assert client.get(f"/media/{read_pdf}/ocr-regions?page=2&auto=1").json()["regions"][0]["text"] == "model words"
    back = client.put(url, json={"page": 2, "text": "modle words"}).json()
    assert not back["source"].startswith("edited") and not back["original"]


def test_a_page_with_no_reading_can_be_typed(read_pdf, client):
    out = client.put(f"/media/{read_pdf}/ocr-correction", json={"page": 1, "text": "typed by hand"})
    assert out.status_code == 200, out.text
    pages = client.get(f"/media/{read_pdf}/page-reads").json()["pages"]
    assert [(p["page"], p["text"]) for p in pages] == [(1, "typed by hand")]


def test_deleting_a_corrected_page_and_undoing_it_brings_the_correction_back(read_pdf, client):
    client.get(f"/media/{read_pdf}/ocr-regions?page=1")
    client.put(f"/media/{read_pdf}/ocr-correction", json={"page": 1, "sections": [{"index": 0, "text": "Timber store"}]})
    binned = client.delete(f"/media/{read_pdf}/page-reads/1").json()["binned_id"]
    restored = client.post(f"/reading-bin/{binned}/restore")
    assert restored.status_code == 200
    region = client.get(f"/media/{read_pdf}/ocr-regions?page=1").json()["regions"][0]
    assert region["text"] == "Timber store" and region["original"] == "Tlmber store" and region["box"]


def test_reading_a_page_again_keeps_the_old_reading_in_the_bin(read_pdf, client, monkeypatch):
    client.put(f"/media/{read_pdf}/ocr-correction", json={"page": 1, "text": "my careful words"})
    monkeypatch.setattr(ocr, "extract_text", lambda path, choice="": "machine words")
    out = client.post(f"/media/{read_pdf}/ocr-page-read?page=1&reader=tesseract").json()
    assert out["text"] == "machine words" and out["binned_id"]
    client.post(f"/reading-bin/{out['binned_id']}/restore")
    pages = client.get(f"/media/{read_pdf}/page-reads").json()["pages"]
    assert [p["text"] for p in pages if p["page"] == 1] == ["my careful words"]


def test_an_attached_file_is_corrected_the_same_way(monkeypatch, client):
    _engine_ready(monkeypatch)
    monkeypatch.setattr(ocr, "extract_regions", lambda path: PAGE)
    from tests.test_ocr_edit import _PNG

    entry = client.post("/entries", json={"content": "a note"}).json()["id"]
    sent = client.post(f"/entries/{entry}/files", files={"file": ("scan.png", _PNG, "image/png")})
    assert sent.status_code == 201, sent.text
    file_id = sent.json()["attachments"][0]["id"]
    client.get(f"/files/{file_id}/ocr-regions")
    out = client.put(f"/files/{file_id}/ocr-correction", json={"page": 0, "sections": [{"index": 1, "text": "2nd block"}]})
    assert out.status_code == 200, out.text
    assert client.get(f"/files/{file_id}/ocr-regions").json()["regions"][1]["text"] == "2nd block"


def test_undoing_a_whole_page_edit_brings_its_boxes_back(read_image, client):
    was = client.get(f"/media/{read_image}/ocr-regions").json()
    client.put(f"/media/{read_image}/ocr-correction", json={"text": "Typed over"})
    typed = client.get(f"/media/{read_image}/ocr-regions").json()
    assert typed["regions"][0]["box"] is None
    back = client.put(f"/media/{read_image}/ocr-correction", json={"was": was})
    assert back.status_code == 200, back.text
    again = client.get(f"/media/{read_image}/ocr-regions").json()
    assert again["source"] == "tesseract"
    assert again["regions"] == was["regions"]
    assert again["readings"][0]["text"] == "Tlmber store\n\nsecond block"
