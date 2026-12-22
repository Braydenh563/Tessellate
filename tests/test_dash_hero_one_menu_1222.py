"""Source text: the banner is drawn by classic scripts with no DOM here; the browser drive is scratchpad/ui-sweeps/hero1222.js.

The owner, 2026-12-22, with a screenshot of the Dashboard's banner: the logo "a little out of proportion and squished
to the left", "having 2 of those meatball menu buttons so close to each other feels a little off", and "All is calm
this evening." said over a reminder that was overdue.
"""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path

import pytest

from tessellate.ai import greeting_compose as gc
from tessellate.ai import greeting_voice

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"


def test_the_pattern_lines_rows_go_in_the_greetings_menu():
    day = (JS / "dash-day.js").read_text(encoding="utf-8")
    body = day[day.index("function dashPatternBit(") : day.index("async function dashTodayLine")]
    assert "kebabMenu(" not in body and "bit.heroRows = rows" in body
    hero = (JS / "dash-hero.js").read_text(encoding="utf-8")
    mount = hero[hero.index("function mount()") : hero.index("// --- the look panel")]
    assert "heroRows" in mount and mount.count("kebabMenu(") == 1


def test_the_logo_is_drawn_near_the_height_of_the_words_beside_it():
    sizes = re.search(r"DASH_EMBLEM_SIZE = \{ full: (\d+), compact: (\d+)", (JS / "dashboard.js").read_text(encoding="utf-8"))
    assert int(sizes[1]) >= 72 and int(sizes[2]) >= 40


@pytest.mark.parametrize("hour", [12, 18])
def test_all_is_calm_is_not_said_over_something_due(hour):
    voice = greeting_voice.voice_of("Speak calmly and gently.", "Calm")
    now = datetime(2026, 12, 22, hour, 30)
    said = {greeting_voice.compose(now, gc.NotebookFacts(total=40), voice, n, due=True)[0] for n in range(40)}
    free = {greeting_voice.compose(now, gc.NotebookFacts(total=40), voice, n)[0] for n in range(40)}
    assert any(line.startswith("All is ") for line in free), "the voice has such a line to leave out"
    assert said and not any(line.startswith("All is ") for line in said)
