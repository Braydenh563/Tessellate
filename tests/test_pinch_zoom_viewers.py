"""Source text: the behaviour is front-end script that pytest cannot run without a browser, so these pin the code's text.

Two-finger zoom on the viewers (DOCUMENTS_PLAN owner bug, "I cant two finger
trackpad zoom in or out on documents or images on the ocr workspace?").

Measured in the running app 2026-11-12: a Ctrl wheel of -10 x5 took the OCR page
pane from Fit to 150% (`scratchpad/ui-sweeps/ocr79.js`, ONLY=zoom), and the same
events took the lightbox picture and a lightbox PDF page column to scale 1.648,
default prevented. These pin the handlers a refactor would otherwise drop."""

from __future__ import annotations

import re
from pathlib import Path
from tests._app_js import frontend_text

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"


def test_the_ocr_page_pane_zooms_on_a_ctrl_wheel_and_on_two_fingers():
    src = frontend_text("library-ocr-wire.js")
    src = src[src.index('const pane = $("ocr-page-pane");') :]
    wheel = src[src.index('pane.addEventListener("wheel"') :][:700]
    assert re.search(r"if \(!event\.ctrlKey\) \{[^}]*return;\s*\}", wheel) and "event.preventDefault()" in wheel
    assert "{ passive: false }" in src[src.index('pane.addEventListener("wheel"') :][:1400]
    for ev in ("touchstart", "touchmove"):
        assert f'pane.addEventListener("{ev}"' in src


def test_the_lightbox_zooms_a_pdf_page_column_on_a_pinch_though_it_owns_plain_scroll():
    src = frontend_text("lightbox-view.js")
    wheel = src[src.index('stage.addEventListener(\n    "wheel"') :][:1800]
    assert "!lb.doc.classList.contains(\"hidden\") && !e.ctrlKey) return" in wheel
    assert "{ passive: false }" in wheel
    assert "lb.zoomTarget = () => (!lb.pdfPages.classList.contains(\"hidden\") ? lb.pdfPages : lb.img);" in src


def test_two_fingers_on_a_lightbox_pdf_zoom_its_pages_not_the_app():
    """Measured at 390 with touch: the picture took a pinch, but over a PDF the browser zoomed the whole app (the
    visual viewport to 4.3) and the pages stayed at 100% (`scratchpad/ui-sweeps/pdfpinch.js`)."""
    src = frontend_text("lightbox-doc.js")
    move = src[src.index('lb.pdfPages.addEventListener("touchmove"') :][:420]
    assert "event.preventDefault()" in move and "lb.setZoom(" in move and "{ passive: false }" in move
    assert 'lb.pdfPages.addEventListener("touchstart"' in src
