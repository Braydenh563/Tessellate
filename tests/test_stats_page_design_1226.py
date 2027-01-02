"""The Statistics page is one page, not a stack of cards (owner, 2026-12-26): the answer in words, then the counts in
rows, then the charts, under one period. What it says and draws is `/statistics`; these hold how it is drawn."""

from __future__ import annotations

import re

from tessellate.ai import stats_book, stats_page, stats_period
from tessellate.ai.stats_phrase import Desk
from tessellate.core.database import Entry
from tests import _stats_notebook as nb
from tests._app_js import JS_DIR
from tests._clock import pin_clock

STATS = (JS_DIR / "statistics.js").read_text(encoding="utf-8")
SAVE = (JS_DIR / "statistics-save.js").read_text(encoding="utf-8")
CSS = (JS_DIR.parent / "css/utilities-lazy.css").read_text(encoding="utf-8")


def _fn(name: str, text: str = STATS) -> str:
    return text.split(f"function {name}(", 1)[1].split("\n  }\n", 1)[0]


def _rule(selector: str) -> str:
    return re.search(rf"(?m)^{re.escape(selector)} \{{\n(.*?)\n\}}", CSS, re.S)[1]


def test_the_page_answers_in_words_before_its_numbers():
    paint = _fn("statsPaint")
    assert paint.index("statsSaid(data.say") < paint.index("statsFigures(data.headline")
    section = _fn("statsSection")
    assert section.index("statsSaid(say") < section.index("statsFigures(figures") < section.index("statsChart(")


def test_a_counted_word_is_a_button_that_opens_what_it_counted():
    said = _fn("statsSaid")
    assert '"link-button"' in said and "open(part.opens)" in said
    #: A category is a person's own words: text, never markup.
    assert "innerHTML" not in said


def test_the_parts_answer_in_the_order_they_are_asked():
    """How much, when, about what, what grows or is left, how it is connected, what was finished."""
    assert [key for key, *_ in stats_page._SECTIONS][:6] == ["writing", "overview", "subjects", "growing", "links", "doing"]


def test_no_part_of_the_page_is_a_card_in_the_card_and_no_figure_is_a_tile():
    for selector in (".stats-section", ".stats-figure"):
        rule = _rule(selector)
        assert "background: var(--surface" not in rule and "border-radius: var(--radius-lg)" not in rule, selector
        assert not re.search(r"\bborder: 1px", rule), selector
    assert "ph:trend" not in STATS, "a change is said in words"
    assert "gradient" not in CSS.split("Which sections the page shows", 1)[0]


def test_a_figure_with_nothing_to_open_is_not_a_button():
    fn = _fn("statsFigure")
    assert "const opens = figure.value ? figure.opens : null;" in fn
    assert 'opens ? el("button", "stats-figure") : el("div", "stats-figure")' in fn


def test_the_focus_timer_is_on_the_page_by_the_widgets_own_function():
    assert "focusTodaySeconds()" in _fn("statsWithFocus")
    assert "focusTodaySeconds" in (JS_DIR / "dashboard-focus.js").read_text(encoding="utf-8").split("Object.assign(window", 1)[1]


def test_the_picture_says_the_same_words():
    assert "page.data.say" in SAVE and "one.say" in SAVE


def test_a_notebook_with_no_link_says_so_and_offers_nothing_to_press(session, monkeypatch):
    """It read "no notes have a link to another yet.", a small letter first, with an empty list behind it."""
    pin_clock(monkeypatch, nb.NOW)
    session.add(Entry(content="# One\n\nA first note.", created_at=nb.NOW.replace(tzinfo=None)))
    session.commit()
    page = stats_page.page(session, nb.NOW, stats_period.named("all", nb.TODAY), 0)
    said = next(section["say"] for section in page["sections"] if section["key"] == "links")
    assert said[0] == "No note has a link to another yet."
    assert [part["text"] for part in said if isinstance(part, dict)] == ["1 note"]


def test_the_same_days_are_counted_once_for_one_page(session):
    """2,000 notes took 0.09 s of filtering the same list for the same days, dozens of times."""
    nb.add(session)
    desk = Desk(stats_book.book(session, nb.NOW), session, nb.NOW, 0)
    month = stats_period.named("month", nb.TODAY)
    assert desk.items("notes", month) is desk.items("notes", month)
    assert desk.items("notes", month) is not desk.items("notes", month, stats_book.Narrow(hours=(9,)))
