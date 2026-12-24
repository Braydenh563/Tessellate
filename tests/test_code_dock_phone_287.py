"""Source text: the phone dock of a code document puts Back and the title first (L-documents-287).

Measured at 390 px touch with scratchpad sweeps outside the suite: Back at the row's start, the title after it."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_phone_code_dock_orders_identity_first():
    css = (ROOT / "frontend" / "css" / "library-lazy.css").read_text(encoding="utf-8")
    at = css.index("L-documents-287")
    block = css[at : css.index("\n}", at)]
    assert "max-width: 599.98px" in css[css.rindex("@media", 0, at) : at]
    assert "#tab-documents.doc-is-code .doc-dock > .doc-dock-identity" in block
    assert "order: -1;" in block and "flex: 1 1 0;" in block
