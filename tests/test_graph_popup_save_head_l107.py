"""Source text: the popup's height is the browser's layout of this markup and CSS, which pytest cannot lay out; it was measured in the running app (numbers below).

L-graph-107: the first edit in the node popup showed Save in a row under the
body, so the popup grew 16px and its body lost 15px and clipped the tags box
(measured 1440x900: popup 465 to 481, body 321 to 306). Save now stands in the
head, whose height does not depend on it."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HTML = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")


def _popup() -> str:
    start = HTML.index('<div id="graph-popup"')
    return HTML[start : HTML.index('id="graph-popup-actions"', start)]


def test_save_is_in_the_head_before_the_close_button() -> None:
    popup = _popup()
    head = popup[popup.index("graph-popup-head") : popup.index('class="graph-popup-body"')]
    assert head.index('id="graph-popup-save"') < head.index('id="graph-popup-close"')


def test_the_row_under_the_body_holds_only_the_status_line() -> None:
    popup = _popup()
    row = popup[popup.index('id="graph-popup-saverow"') :]
    assert 'id="graph-popup-status"' in row
    assert "<button" not in row


def test_save_never_shrinks_or_stretches_in_the_head() -> None:
    css = (ROOT / "frontend" / "css" / "04-chat-dock-appearance.css").read_text(encoding="utf-8")
    rule = re.search(r"\.graph-popup-head > #graph-popup-save,[^{]*\{([^}]*)\}", css)
    assert rule and "flex: none" in rule.group(1)
