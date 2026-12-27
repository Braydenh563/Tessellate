"""A chat starter past the pane's edge is under the composer and cannot be tapped: it goes. The first one stays, and
the emblem, heading and line give way for it (390x600 and 390x440 showed none, L-ui-modernisation-11702)."""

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


@pytest.mark.parametrize("room, shown", [(96, [True, False]), (140, [True, False]), (210, [True, False]), (260, [True, True])])
def test_a_starter_past_the_pane_goes(room, shown):
    body = f"pane.clientHeight = {room}; fitChatEmpty(); return chips.map((c) => !c.names.has('hidden'));"
    assert run(function("settings-panes.js", "fitChatEmpty"), STANDS, body) == shown


#: The same card with its emblem, heading and line, which give way for the first starter.
DRESSED = """
const hidden = (e) => e.names.has('hidden');
const emblem = el(20, 52), title = el(78, 30), line = el(112, 36);
const pair = [el(155, 44), el(204, 44)];
const flow = [emblem, title, line, ...pair];
flow.forEach((e) => { const own = e.offsetHeight; Object.defineProperty(e, 'offsetTop', { get: () =>
  10 + flow.slice(0, flow.indexOf(e)).reduce((sum, b) => sum + (hidden(b) ? 0 : b.offsetHeight + 6), 0) }); });
const parts = { ':scope > #chat-empty-emblem': emblem, ':scope > .empty-title': title, ':scope > .chat-empty-line': line };
empty.querySelectorAll = () => pair; empty.querySelector = (q) => parts[q] || null;
"""


@pytest.mark.parametrize("room, gone", [(260, []), (180, ["emblem"]), (100, ["emblem", "title"]), (70, ["emblem", "title", "line"])])
def test_the_art_and_heading_give_way_for_the_first_starter(room, gone):
    body = (f"pane.clientHeight = {room}; fitChatEmpty(); return [!hidden(pair[0]), "
            "Object.entries({ emblem, title, line }).filter(([, e]) => hidden(e)).map(([n]) => n)];")
    assert run(function("settings-panes.js", "fitChatEmpty"), STANDS + DRESSED, body) == [True, gone]
