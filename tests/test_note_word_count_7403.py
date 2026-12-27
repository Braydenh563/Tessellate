"""Source text: L-chat-7403, "One word count for a note everywhere": the total over raw content and the total of
`note_words` differed (793 and 662), and a title-only note was 0 words in answers and more on its card.

The one rule is the answers' (`composer_frame.note_words`, audit 1030 Z10): tokens holding a letter or a digit,
not a ticked box, not the title line, not the properties block; the page's `wordCount.own` (the words kept) is its twin."""

from __future__ import annotations

import json
from datetime import datetime

import pytest

from tessellate.ai import composer_frame, slash_more
from tessellate.api import routes_graph
from tessellate.entry import manager
from tests._js_run import JS, function, run

CASES = [
    ("# Gift ideas for mum", 0),
    ("# Lisbon trip\n\n- [x] book flights\n- [ ] pack two bags\n\nHotel — near the **tram**", 9),
    ("---\nstatus: open\n---\n# Plan\n\nring the bank", 3),
    ("Suica card", 2),
    ("今日は雨\n\n- [x] 傘", 5),
]


@pytest.mark.parametrize(("text", "words"), CASES)
def test_the_rule(text: str, words: int):
    assert composer_frame.note_words(text) == words
    assert routes_graph._word_count(text) == words  # noqa: SLF001


def test_the_page_counts_as_the_server_does():
    pieces = [function("settings-wiring.js", "wordCount"), function("shell-reminders.js", "stripFrontmatter"), function("settings-wiring.js", "wordCount.own")]
    pieces.append(next(line for line in (JS / "settings-wiring.js").read_text(encoding="utf-8").split("\n") if line.startswith("const WORD_PER_CHARACTER")))
    got = run("\n".join(pieces), "", f"return {json.dumps([text for text, _ in CASES])}.map((t) => wordCount(wordCount.own(t)));")
    assert got == [words for _, words in CASES]


def test_the_list_row_and_the_statistics_say_the_same(client, session):
    for text, _ in CASES:
        manager.create_entry(session, text)
    session.commit()
    total = sum(words for _, words in CASES)
    rows = client.get("/entries", params={"preview": 1}).json()
    rows = rows if isinstance(rows, list) else rows["entries"]
    assert sum(row["word_count"] for row in rows) == total
    assert f"{total:,} word" in slash_more._stats(session, "", datetime(2026, 12, 26, 12, 0))  # noqa: SLF001
