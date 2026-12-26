"""Composer audit 2026-12-12, L-chat-624 (the rest of L-chat-478): the week
listing in detail said a headed note as its markdown ("Decisions. - Launch
moves to 15 January. ... ## Actions. - Lena: ...") and a title-less note's
link, whose text already ends in a stop, took a second one ("day.](...).").
A headed note is now said as its lines without heading or bullet marks, and a
line that already ends in a stop gets no second. Fixed clock: Saturday 12
December 2026."""

from __future__ import annotations

import re

from tests._clock import pin_clock
from tests._seed_composer_1212 import NOW, seed
from tests.test_chat_quiz_route_l283 import _chat


def test_the_week_in_detail_says_no_markdown_and_one_stop(client, session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    seed(session)
    said = _chat(client, "what happened this week in detail")["text"]
    sync = next(line for line in said.splitlines() if "Project sync" in line)
    #: Read aloud: "Wed 9 Dec: Project sync: Launch moves to 15 January. Export moves to January. Lena: update the roadmap. ..."
    assert "Project sync**](#/notes/" in sync and "): Launch moves to 15 January. Export moves to January. Lena: update the roadmap." in sync, sync
    assert "##" not in said and " - " not in said and "Decisions." not in said, said
    #: Read aloud: "Thu 10 Dec: Slept 5 hours, felt awful all day." with one stop.
    assert re.search(r"\*\*Thu 10 Dec:\*\* \[Slept 5 hours, felt awful all day\.\]\(#/notes/\d+\)$", said, re.M), said
    assert ".." not in said and not re.search(r"[.!?]\]\(#/notes/\d+\)\.", said), said
