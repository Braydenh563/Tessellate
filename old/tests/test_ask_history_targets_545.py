"""Source text: a hit area is measured only in a browser; this pins the rules that give Ask's history controls the target floor (L-chat-545).

Measured at 390x844 touch before the fix: Pinned only 138x32, Clear 84x32,
Close 44x32 (the toolbar's own 32px height), pin and delete 40x40
(`.icon-btn`'s dense height). `--target-min` is 44 under touch and 28 on a
desktop, so a min-height of the larger of it and the strip's height lifts the phone
and leaves the desktop as it was.
"""

from __future__ import annotations

import re
from pathlib import Path

CSS = (Path(__file__).resolve().parents[1] / "frontend" / "css" / "01-forms-settings.css").read_text(encoding="utf-8")


def _rule(selector: str) -> str:
    match = re.search(re.escape(selector) + r" \{([^}]*)\}", CSS)
    assert match, selector
    return match.group(1)


def test_the_history_toolbar_takes_the_target_floor():
    # Lane A's merged form: the toolbar's own --control-h takes the floor and its buttons read it.
    assert "--control-h: max(var(--control-h-lg), var(--target-min));" in _rule("\n.ask-history-toolbar")
    assert "min-height: var(--control-h);" in _rule(".ask-history-toolbar > button:not(.menu-item)")


def test_pin_and_delete_take_the_target_floor():
    body = _rule("\n.icon-btn")
    # `--control-h-dense` is 1.75rem, the desktop floor too, and 40 under touch where the floor is 44.
    #: Both lanes fixed 545; the merged rule keeps the dense size on a desktop (target-min is 28 there) and the floor on touch.
    assert "width: max(var(--control-h-dense), var(--target-min));" in body
    assert "height: max(var(--control-h-dense), var(--target-min));" in body
