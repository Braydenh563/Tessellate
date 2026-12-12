"""Source text: the browser logs "Blocked script execution in 'about:blank'" only when a sandboxed frame exists, so the rule is where the frame is made, which a browser-less test can only read as text (measured in Playwright: 4 errors and 1 frame before, 0 and 0 after, for a .txt opened in the lightbox).

The HTML preview frame is made when the preview is asked for and removed when
it is closed; it never sits empty in the page, and its sandbox keeps no token.
"""

from __future__ import annotations

from pathlib import Path

JS = Path(__file__).resolve().parent.parent / "frontend" / "js"


def test_doc_frame_is_not_made_at_open():
    text = (JS / "lightbox-doc.js").read_text(encoding="utf-8")
    assert "lb.docFrame = null;" in text
    assert "lb.doc.append(lb.docNote, lb.docBody, lb.docEdit, lb.pdfPages);" in text


def test_doc_frame_stays_fully_sandboxed():
    text = (JS / "lightbox-doc.js").read_text(encoding="utf-8")
    assert 'frame.setAttribute("sandbox", "");' in text
    assert "allow-scripts" not in text


def test_doc_frame_is_removed_not_blanked():
    text = (JS / "lightbox-read.js").read_text(encoding="utf-8")
    assert "lb.docFrame?.remove();" in text
    assert 'src = "about:blank"' not in text
    assert "lb.makeDocFrame()" in text
