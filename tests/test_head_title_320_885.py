"""Source text: a width needs a browser (measured in the running app).

L-chat-885: at 320 px the calculator sheet's title "Calculator and equations"
was cut to an ellipsis (214 px of words in 201). A sheet title wraps instead."""

from __future__ import annotations

from pathlib import Path

CSS = (Path(__file__).resolve().parents[1] / "frontend/css/popup-anatomy-lazy.css").read_text(encoding="utf-8")


def test_a_sheet_title_wraps_rather_than_cuts():
    rule = CSS[CSS.index(".dialog-head .dialog-head-title.sheet-title {") :].split("}")[0]
    assert "white-space: normal" in rule
