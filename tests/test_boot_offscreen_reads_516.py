"""Source text: the boot reads run in a browser at 4x CPU (measured by hand, 36 fetches at boot); here only the wiring is held.

L-general-516: a read whose surface is not on screen waits for that tab's first show.

At a dashboard boot the Notes and Chat tabs' own reads (recent questions, suggestions, most used, the chat
skills, the chat list and its folders, the Tidy count, the map-chip board index for note rows) ran at the warm
build, 4 to 6 s in, although no one had opened those tabs. `revealTab.onFirst(tab, run)` runs them the first time
the tab is shown (at once when it already was). A count the dashboard or a dock shows at boot (the Ask history
badge) stays where it was.
"""

from __future__ import annotations

import re

from pathlib import Path

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"


def _text(name: str) -> str:
    return (JS / name).read_text(encoding="utf-8")


def _line(text: str, needle: str) -> str:
    return next(line for line in text.splitlines() if needle in line)


def test_the_first_show_hook_exists_and_fires_after_the_press():
    nav = _text("navigation.js")
    assert "revealTab.onFirst = " in nav
    body = nav[nav.index("function revealTab(") :]
    # fired from revealTab itself, after the page flipped, and not inside the press frame
    assert re.search(r"revealTab\.firsts\.set\(name, true\)", body)
    assert "setTimeout" in body[body.index("revealTab.firsts.get(name)") :][:400]


def test_notes_and_chat_reads_wait_for_the_tab():
    app = _text("app.js")
    notes = _line(app, 'onSurface("notes", () => { loadAskHistoryBadge')
    assert "loadRecentQuestions" in notes and "revealTab.onFirst(\"notes\"" in notes
    assert notes.index("loadAskHistoryBadge") < notes.index("onFirst"), "the badge is read at the build, as before"
    assert not re.search(r"onSurface\(\"notes\", \(\) => \{ loadRecentQuestions", app)
    chat = app[app.index('step("set up chat options"') :][:900]
    assert 'revealTab.onFirst("chat"' in chat and "loadChatSkills" in chat
    assert 'onFirst("chat", loadConversationList)' in app


def test_the_tidy_count_and_map_chips_wait_for_notes():
    tidy = _text("tidy.js")
    assert 'revealTab.onFirst("notes", () => pageArrives.soon($("notes-tidy"), tidyBadge(true)))' in tidy
    assert "tidyWatchList();" in _line(tidy, 'onSurface("notes"')
    load = _text("notes-list-load.js")
    chips = load[load.index("function ensureMapChipsFor(") :][:900]
    assert 'revealTab.onFirst("notes"' in chips


def test_a_draw_younger_than_a_minute_keeps_its_words_when_the_bucket_turns():
    """A boot that straddles the three-minute bucket edge redrew the greeting line at the first minute tick,
    six reads (stats, goals, patterns, reminders, today line, day) 6 s after the draw that had just made them."""
    dash = _text("dashboard.js")
    assert "(dashLine.at = Date.now())" in dash
    tick = _line(dash, "dashLineDraw() !== dashLine.bucket")
    assert "Date.now() - dashLine.at > 60000" in tick
