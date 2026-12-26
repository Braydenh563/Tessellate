"""Source text: the line is drawn by the page. The feed files a note under the day it names, so a day can be empty
while notes were written on it: "Nothing written today yet" sat above two notes written that minute."""

from __future__ import annotations

from pathlib import Path


def test_an_empty_day_does_not_claim_nothing_was_written():
    js = (Path(__file__).resolve().parents[1] / "frontend/js/timeline.js").read_text(encoding="utf-8")
    assert "`Nothing for ${" in js
    assert "`Nothing written ${{ day" not in js
