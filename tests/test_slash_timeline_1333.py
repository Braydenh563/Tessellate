"""/today, /recent and the "nothing written today, your notes run from X to Y"
answer draw a small timeline strip under their words (INBOX 1333 b: "if it
says that I wrote no notes today and that my notes only go from one date to
another then it can graph that"). The strip is a `panel` event the lazy reply
kit draws with the Statistics card's spark line (reply-kit.js)."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pytest

from tessellate.entry import manager
from tests.test_composer_route_688 import _ask
from tests import _js_scope
from tests._clock import pin_clock
from tests._app_js import frontend_text

ROOT = Path(__file__).resolve().parents[1]
NOW = datetime(2026, 10, 30, 9, 0)


@pytest.fixture()
def clock(monkeypatch):
    pin_clock(monkeypatch, NOW)


def _note(session, when: datetime, text: str = "A note") -> None:
    entry = manager.create_entry(session, f"# {text}\n\nBody of {text}.")
    entry.created_at = entry.updated_at = when
    session.commit()


def _strip(out: dict) -> dict:
    strips = [p for p in out.get("panel", []) if p["panel"] == "timeline"]
    assert len(strips) == 1, out.get("panel")
    return strips[0]


@pytest.fixture()
def spread(session):
    for when in (datetime(2026, 7, 16, 10), datetime(2026, 9, 1, 10), datetime(2026, 10, 16, 10)):
        _note(session, when, when.strftime("Note %d %b"))


def test_nothing_today_graphs_where_the_notes_run(client, clock, spread):
    out = _ask(client, "/today", use_tools=False)
    assert "today" in out["text"].lower() and "16 July" in out["text"]
    strip = _strip(out)
    assert (strip["by"], strip["from"], strip["to"], strip["title"]) == ("week", "16 Jul", "Today", "Notes per week")
    #: 107 days from 16 July to 30 October, a week a point; one note in each of three.
    assert len(strip["points"]) == 16 and sum(strip["points"]) == 3
    assert len(strip["labels"]) == 16 and strip["labels"][1] > strip["labels"][0]
    assert [strip["points"][i] for i in (0, 6, 13)] == [1, 1, 1] and strip["points"][-1] == 0


def test_notes_today_draw_the_day_by_the_hour(client, clock, spread, session):
    _note(session, datetime(2026, 10, 30, 8, 10), "Early")
    _note(session, datetime(2026, 10, 30, 9, 0), "Nine")
    strip = _strip(_ask(client, "/today", use_tools=False))
    assert (strip["by"], strip["from"], strip["to"]) == ("hour", "00:00", "23:00")
    assert len(strip["points"]) == 24 and strip["points"][8] == strip["points"][9] == 1 and sum(strip["points"]) == 2
    assert strip["labels"][0] == "00:00" and strip["labels"][9] == "09:00" and len(strip["labels"]) == 24


def test_recent_draws_the_span_of_the_notes_it_lists(client, clock, spread):
    strip = _strip(_ask(client, "/recent 2", use_tools=False))
    assert (strip["by"], strip["from"], strip["to"]) == ("week", "1 Sep", "16 Oct")
    assert len(strip["points"]) == 7 and strip["points"][0] == strip["points"][6] == 1 and sum(strip["points"]) == 2


def test_made_a_span_with_notes_draws_it_by_the_day(client, clock, spread, session):
    _note(session, datetime(2026, 10, 28, 12), "Two days ago")
    strip = _strip(_ask(client, "/made last 7 days", use_tools=False))
    assert strip["by"] == "day" and strip["to"] == "Today" and sum(strip["points"]) == 1


def test_a_long_notebook_is_drawn_by_the_month(client, clock, spread, session):
    _note(session, datetime(2025, 1, 15, 10), "Long ago")
    strip = _strip(_ask(client, "/today", use_tools=False))
    assert (strip["by"], strip["from"]) == ("month", "15 Jan 2025") and len(strip["points"]) == 22 and sum(strip["points"]) == 4
    assert strip["labels"][0] == "2025-01" and len(strip["labels"]) == 22


def test_the_words_with_no_model_carry_the_strip_too(client, clock, spread):
    out = _ask(client, "what did I write today", use_tools=False)
    strip = _strip(out)
    assert strip["to"] == "Today" and sum(strip["points"]) == 3


def test_nothing_to_draw_draws_nothing(client, clock, session):
    assert "panel" not in _ask(client, "/today", use_tools=False)
    _note(session, datetime(2026, 10, 16, 10))
    #: One note is a point, not a line; a command that names no time has no strip.
    assert "panel" not in _ask(client, "/count", use_tools=False)
    assert "panel" not in _ask(client, "/tags", use_tools=False)


#: The strip was a bare spark; the owner (2026-11-12) could not read a value
#: off it, so it is the chart recipe's line now, with a tooltip and a table.
def test_the_reply_kit_draws_a_timeline_panel_with_the_chart_recipe():
    kit = _js_scope.unwrapped(frontend_text("reply-kit.js"))
    assert "timeline: (event) => replyTimelinePanel(event)" in kit
    body = kit.split("function replyTimelinePanel", 1)[1].split("\n}\n", 1)[0]
    assert "drawAskChart(" in body and "event.points" in body and "event.labels" in body


def test_every_chart_shows_its_values_and_fits_its_labels():
    js = (ROOT / "frontend" / "js" / "ask-chart.js").read_text(encoding="utf-8")
    draw = js.split("function drawAskChart", 1)[1].split("\n  }\n", 1)[0]
    assert "interactive: true" in draw
    # The scatter kind (L-chat-229) got its own fixed room, so the call is a ternary now; the intent (an x label is cut
    # to the slot it owns, `slot * every`) is unchanged.
    assert "askChartFit(askChartLabel(chart, row.label), placed ? 80 : slot * every" in js
    css = (ROOT / "frontend" / "css" / "03-dashboard-widgets.css").read_text(encoding="utf-8")
    assert ".ask-chart-tip {" in css and ".ask-chart-hit {" in css


#: "Show notes per week" in Agent mode listed this week's notes and said there
#: were none (the owner, 2026-11-12: "I have notes across many weeks??"): a
#: chart asked for by its period is the chart, in both modes.
@pytest.mark.parametrize("tools", [False, True])
@pytest.mark.parametrize("history", [[], [
    {"question": "Show notes per weekday", "answer": "Here are your notes per weekday. I can also draw notes per tag."},
    {"question": "Which tags do I use most?", "answer": "Your most-used tags: #gym (4), #study (3)."},
]])
def test_notes_per_week_draws_the_weeks_in_both_modes(client, clock, spread, tools, history):
    out = _ask(client, "Show notes per week", use_tools=tools, history=history)
    assert "no notes that fit" not in out["text"]
    assert "Here are your notes" in out["text"], out["text"]
    strip = _strip(out)
    assert sum(strip["points"]) == 3


def test_notes_per_week_is_the_chart_with_a_model_up(client, clock, spread, fake_ollama):
    out = _ask(client, "Show notes per week", use_tools=True)
    assert out["text"].startswith("Here are your notes per week"), out["text"]
    assert sum(_strip(out)["points"]) == 3


#: A filtered or summarised ask is the agent's, not the whole-notebook chart (review of PR 216).
@pytest.mark.parametrize("question", [
    "show me my notes by tag recipes",
    "give me a summary of my notes by category",
    "show me the meeting notes by tag urgent and summarise them",
    "Show me my notes per week about the garden project",
])
def test_a_filtered_chart_ask_reaches_the_agent(client, clock, spread, fake_ollama, session, question):
    manager.create_entry(session, "# Soup\n\nA recipe.", category_name="Work", tags=["recipes"])
    session.commit()
    out = _ask(client, question, use_tools=True)
    assert not out["text"].startswith("Here are your notes"), out["text"]
    assert fake_ollama.chat_calls or fake_ollama.tool_rounds


def test_a_category_and_a_month_are_answered_from_the_rows_with_a_model_up(client, clock, spread, fake_ollama, session):
    """Two fields of a note and no reading: said at once from the tables since L-chat-3660, never the whole-notebook chart."""
    manager.create_entry(session, "# Soup\n\nA recipe.", category_name="Work", tags=["recipes"])
    session.commit()
    assert _ask(client, "Show notes by category Work from last month", use_tools=True)["text"] == "You have no notes in Work made last month."


def test_a_chart_ask_about_selected_notes_is_not_the_whole_notebook(client, clock, spread, fake_ollama, session):
    from tessellate.core.database import Entry

    note = session.query(Entry).first()
    out = _ask(client, "Show notes per week", use_tools=True, note_ids=[note.id])
    assert not out["text"].startswith("Here are your notes"), out["text"]


@pytest.mark.parametrize("question", ["show notes per week", "Show me my notes per week, please", "draw notes by month."])
def test_a_plain_chart_ask_still_charts(client, clock, spread, fake_ollama, session, question):
    manager.create_entry(session, "# Soup\n\nA recipe.", category_name="Work", tags=["recipes"])
    session.commit()
    assert _ask(client, question, use_tools=True)["text"].startswith("Here are your notes")
