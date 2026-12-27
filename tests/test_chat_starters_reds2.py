"""A chat starter past the pane's edge is under the composer and cannot be tapped: it goes, the first one too
(390x560 and 390x440 had it at 282 to 326 in a pane ending at 267)."""

from __future__ import annotations

import pytest

from tests._js_run import function, run

#: The welcome as laid out: offsets from the pane's top, as Chromium measured them at 390px wide.
STANDS = """
const el = (offsetTop, offsetHeight) => { const names = new Set(); return { offsetTop, offsetHeight, offsetParent: null, names,
  classList: { add: (n) => names.add(n), remove: (n) => names.delete(n), contains: (n) => names.has(n) } }; };
const chips = [el(155, 44), el(204, 44)];
const empty = Object.assign(el(10, 209), { dataset: {}, querySelectorAll: () => chips, querySelector: () => null });
const pane = Object.assign(el(0, 0), { querySelector: () => empty, closest: () => null });
const document = { getElementById: () => pane };
const performance = { now: () => 1000 };
"""


@pytest.mark.parametrize("room, shown", [(96, [False, False]), (140, [False, False]), (210, [True, False]), (260, [True, True])])
def test_a_starter_past_the_pane_goes(room, shown):
    body = f"pane.clientHeight = {room}; fitChatEmpty(); return chips.map((c) => !c.names.has('hidden'));"
    assert run(function("settings-panes.js", "fitChatEmpty"), STANDS, body) == shown
