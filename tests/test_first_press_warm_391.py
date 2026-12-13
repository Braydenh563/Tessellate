"""The first press of a tab finds its code and its page ready (L-ui-modernisation-391).

The owner's lag log: only the first switch to a tab is slow (336 to 536 ms). Traced at 4x
CPU with 2,000 notes, the first Notes press fetched and ran nine small bundles and four
sheets in its own frame, and Chat's page was still unparsed inside its press. The
bundles now arrive one per idle slice (Notes) or on intent (Chat), and the page parse-ahead
takes the tab pages before Settings. Graph and Library stay on intent (L-general-154).
"""

from __future__ import annotations

import re

from tests._app_js import JS_DIR

HEAVY = {"graph", "libraryList", "library", "timeline", "documents", "board"}


def _text(name: str) -> str:
    return (JS_DIR / name).read_text(encoding="utf-8")


def _known_modules() -> set[str]:
    both = _text("app.js") + _text("lazy-entries.js")
    return set(re.findall(r"^  (\w+): \[", both, re.M))


def _idle_list() -> list[str]:
    block = re.search(r"firstPress: \[(.*?)\]", _text("settings-body.js"), re.S)
    assert block, "the idle warm of Notes' first-press bundles is gone from settings-body.js"
    return re.findall(r'"(\w+)"', block.group(1))


def test_idle_warm_names_real_small_modules():
    names = _idle_list()
    assert len(names) >= 8
    assert set(names) <= _known_modules(), set(names) - _known_modules()
    assert not set(names) & HEAVY, "graph and library code warms on intent, never in idle (L-general-154)"


def test_idle_warm_is_one_bundle_per_slot():
    src = _text("settings-body.js")
    assert "SURFACES.firstPress.shift()" in src
    assert "window.ensureModule?.(bundle)).then(() => SURFACES.warmLater(300))" in src, "the next bundle waits for the last to run and an idle slot"


def test_chat_bundles_warm_on_the_pointers_way():
    src = _text("lazy-entries.js")
    row = next(line for line in src.splitlines() if '"#tab-btn-chat"' in line)
    for name in ("chatList", "skills", "chatTurn"):
        assert f'"{name}"' in row
    assert "chat-order.js" in row and "chat-folders.js" in row


def test_page_parse_ahead_takes_the_tab_pages_before_settings():
    src = _text("settings-body.js")
    order = re.search(r'\[("notes"[^\]]*"settings")\]\.map\(', src)
    assert order, "warm() lost its priority list"
    names = re.findall(r'"(\w+)"', order.group(1))
    assert names[0] == "notes" and names.index("chat") < names.index("settings")
    assert names.index("reminders") < names.index("settings")
