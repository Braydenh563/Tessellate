"""Source text: the behaviour needs a laid-out browser; measured there, the source is pinned here.

L-whiteboard-1587: a toast steps aside for an open modal overlay dialog's fields, not only its buttons."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_toast_yield_counts_modal_overlay_controls():
    js = (ROOT / "frontend/js/status.js").read_text()
    body = js[js.index("function toastYield") :].split("\n}\n")[0]
    assert ".modal-overlay[role=dialog][aria-modal=true]:not(#settings-modal)" in body
    assert "select, input, textarea" in body and "#settings-modal" in body
