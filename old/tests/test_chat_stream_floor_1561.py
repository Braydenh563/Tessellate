"""Source text: what a streamed chat answer costs besides its own render (L-general-1561).

A 12,000-character answer from a fake model at 4x CPU (stream.js, LoAF plus a trace): the rows named
`lag-watch.js` were its own rAF and timer wrappers, standing for other callbacks. Two of those did work twice
a frame: the back-to-top button's timer read Chat's scroller (a tab that never shows the button) after the
frame, laying out the growing answer again (3.5 s of the stream); and the same status words were written on
every delta, a new text node inside `.chat-dock`, whose `:has()` rules restyled the dock each time (5,788
invalidations).
"""

from __future__ import annotations

import re

from tests._app_js import frontend_text


def _between(text: str, start: str, end: str) -> str:
    i = text.index(start)
    return text[i : text.index(end, i)]


def test_the_back_to_top_check_reads_no_scroller_on_a_tab_that_never_shows_it():
    update = _between(frontend_text("navigation-scroll.js"), "const update = () => {", "button.classList.toggle")
    read = next(line for line in update.splitlines() if "target.scrollTop" in line)
    assert "!NO_SCROLL_TOP_TABS.has(tab)" in read.split("?")[0], read


def test_the_chat_status_words_are_written_only_when_they_change():
    text = frontend_text("chat-turn-stream.js")
    assert not re.search(r'status\.textContent = "The model is', text)
    assert "const statusTo = (text) => status.textContent !== text && (status.textContent = text);" in text
    for words in ("thinking", "writing", "making changes"):
        assert f'statusTo("The model is {words}…")' in text


def test_the_jump_pill_label_is_written_only_when_it_changes():
    sync = _between(frontend_text("chat-agent.js"), "function syncChatJumpLatest()", "\n}\n")
    assert "label.textContent = streaming ?" not in sync
    assert "label.textContent !== words" in sync
