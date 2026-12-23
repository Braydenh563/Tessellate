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


CSS = Path(__file__).resolve().parents[1] / "frontend" / "css"


def _mount() -> str:
    hero = (JS / "dash-hero.js").read_text(encoding="utf-8")
    return hero[hero.index("function mount()") : hero.index("// --- the look panel")]


def test_the_greetings_menu_is_three_rows_and_the_pattern_keeps_its_own():
    """The owner, 2026-12-22, later the same day, of the one menu that had taken the pattern's rows in: "this dropdown
    feels overloaded" (sixteen rows, three groups, a scrollbar). The banner still has one meatball button; the
    pattern's rows are behind words at the end of its own line."""
    mount = _mount()
    assert mount.count("kebabMenu(") == 1 and "atternRows" not in mount and "heroRows" not in mount
    assert "...voiceRows()" not in mount, "the voices are a list behind their one row"
    day = (JS / "dash-day.js").read_text(encoding="utf-8")
    body = day[day.index("function dashPatternBit(") : day.index("async function dashTodayLine")]
    assert body.count("kebabMenu(null") == 1 and 'classList.remove("icon-only"' in body, "worded, not a second meatball"
    assert "heroRows" not in body


def test_no_two_voices_show_one_face():
    hero = (JS / "dash-hero.js").read_text(encoding="utf-8")
    rows = hero[hero.index("function voiceRow()") : hero.index("function mount()")]
    assert "ph:chat-circle Same as Chat" in rows, "it follows Chat, so it wears Chat's glyph and not the face of whoever Chat has now"


def _rule(text: str, selector: str) -> str:
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    found = re.search(r"(?:^|\})\s*" + re.escape(selector) + r"\s*\{([^}]*)\}", text)
    assert found, selector
    return found[1]


def test_the_lines_beside_the_logo_share_one_step_and_one_style():
    """Measured before: 29, 24.4 and 20.4px between the lines, three styles under the title, the clock 4 to 54px off the
    title's baseline."""
    base = (CSS / "01-forms-settings.css").read_text(encoding="utf-8")
    support = _rule(base, ".dash-fact,\n.dash-submessage,\n.dash-clock-date")
    #: The step without the palette's density: the hero changed height with the theme (the owner, 2026-12-23).
    assert "line-height: calc(var(--space-8) / var(--density))" in support and "margin: 0" in support and "font-size: var(--text-md)" in support
    hero = _rule(base, ".dash-hero")
    assert "display: grid" in hero and "align-items: baseline" in hero


def test_the_logo_is_sized_by_the_words_beside_it():
    """Its size was one number, so it stopped short of the last of four lines and stood over two."""
    sizes = re.search(r"DASH_EMBLEM_SIZE = \{ full: (\d+), compact: (\d+)", (JS / "dashboard.js").read_text(encoding="utf-8"))
    assert int(sizes[1]) >= 72 and int(sizes[2]) >= 40
    base = (CSS / "01-forms-settings.css").read_text(encoding="utf-8")
    assert re.search(r"width: clamp\(.*var\(--dash-block\)", _rule(base, ".dash-hero-emblem"))
    assert '"--dash-block"' in (JS / "dash-hero.js").read_text(encoding="utf-8")


@pytest.mark.parametrize("hour", [12, 18])
def test_all_is_calm_is_not_said_over_something_due(hour):
    voice = greeting_voice.voice_of("Speak calmly and gently.", "Calm")
    now = datetime(2026, 12, 22, hour, 30)
    said = {greeting_voice.compose(now, gc.NotebookFacts(total=40), voice, n, due=True)[0] for n in range(40)}
    free = {greeting_voice.compose(now, gc.NotebookFacts(total=40), voice, n)[0] for n in range(40)}
    assert any(line.startswith("All is ") for line in free), "the voice has such a line to leave out"
    assert said and not any(line.startswith("All is ") for line in said)
