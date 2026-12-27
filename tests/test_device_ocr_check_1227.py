"""Source text: the check runs only against an installed app on Windows.

The installed app's picture check (packaging/device_check.py) asks whether Tesseract is here, not whether
anything can read: `/ocr-readers` answers `tesseract: true` for any ready reader, RapidOCR included, so the check
failed every Windows run with "Tesseract is here" (L-general-4668)."""

from pathlib import Path

from tessellate.api import routes_files_ocr


def test_the_check_reads_the_engines_own_tesseract(monkeypatch):
    source = (Path(__file__).parents[1] / "packaging" / "device_check.py").read_text(encoding="utf-8")
    assert 'readers["engine"]["tesseract"]' in source and 'readers["tesseract"]' not in source

    only_rapidocr = {"ready": True, "engine": "rapidocr", "tesseract": False, "rapidocr": True}
    monkeypatch.setattr(routes_files_ocr.ocr, "engine_status", lambda: only_rapidocr)
    answer = routes_files_ocr._look_at_readers()
    assert answer.tesseract is True and answer.engine["tesseract"] is False
