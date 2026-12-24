"""Every optional package's feature carries the one notice (INBOX 1748, Q27).

`extraNoticeMount(host, id)` is called where each registry package's feature
opens; the host is an empty slot in index.html or the surface's own element.
"""

from __future__ import annotations

import re
from pathlib import Path

from tessellate.core import extras
from tests._app_js import index_html_text, with_pieces, MOVED_OUT

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"
HTML = index_html_text()


def _read(name: str) -> str:
    return with_pieces(name) if name in MOVED_OUT else (JS / name).read_text(encoding="utf-8")


def test_every_remaining_feature_mounts_its_notice() -> None:
    # documents, semantic and searxng moved with loadPrefs into settings-prefs.js (Sh1 P12, fc806ad6d).
    where = {
        "voice": "gesture-kit.js",  # where Dictate is pressed, not on every visit to Capture (2026-12-22)
        "translate": "translate.js",
        "languagetool": "documents-dictionary.js",  # the sheet moved out of documents.js (L327)
        "documents": "settings-prefs.js",
        "semantic": "settings-prefs.js",
        "needle": "status.js",
        "localllm": "status.js",
        "searxng": "settings-prefs.js",
    }
    for ident, name in where.items():
        text = _read(name) + (_read("status-settings.js") if name == "status.js" else "")
        assert re.search(r'extraNoticeMount\([^;]*["`]' + ident + r'["`]', text) or (
            ident in ("needle", "localllm") and "extraNoticeMount($(`xn-${id}`), id)" in text
        ), (ident, name)


def test_the_python_runner_offers_its_install_as_a_chip() -> None:
    #: The pyodide notice card became a status-bar chip that reveals the Packages row (28b9e69f, L-documents-1545).
    assert 'revealFeature("extra-row", "pyodide")' in _read("documents-code-tools.js")


def test_the_slots_exist_once() -> None:
    for slot in ("voice", "languagetool", "documents", "semantic", "needle", "localllm"):
        assert HTML.count(f'id="xn-{slot}"') == 1, slot


def test_the_rapidocr_card_says_what_was_measured() -> None:
    row = next(e for e in extras.EXTRAS if e.id == "rapidocr")
    #: Measured again for rapidocr 3 (L-general-3390), and written once: the dialog reads it from the row.
    assert "115 MB" in row.size and "77 MB" in row.size
    assert "rapidocr_size" in _read("ocr-engine.js") and "140 MB" not in _read("ocr-engine.js")
