"""Source text: the last test reads ask-chart.js and a stylesheet, since which
summary rule boxes "The numbers" is CSS pytest cannot lay out (measured in a
browser: 33px boxed to 28px plain). The rest ask the composer and the route.

L-chat-467 (the owner, 2026-12-12, model off): "What's on today?" after a
"whatsupp" was answered "Today, you wrote nothing down. The last thing you
wrote was 11 November." with a notes-per-week chart: the recall's empty
window. It asks for the day's agenda (reminders, meetings, dated notes),
or a plain "nothing is planned" with the next thing coming. "What did I
write today" still asks what was written. Composer tests are the boundary;
the last ones ask through the chat route."""

from __future__ import annotations

import json
from datetime import datetime, timezone

import pytest

from tessellate.ai import composer_plan
from tessellate.ai.composer_study import Ctx
from tessellate.entry import manager
from tests._clock import pin_clock

NOW = datetime(2026, 12, 12, 10, 0)
DENTIST = {"id": 7, "content": "Dentist appointment on 15 December 2026 at 9am.", "title": "Dentist"}
AGENDA = ["What's on today?", "what's on today", "what do I have today", "anything on today", "what have I got on today"]


def _answer(question: str, *, notes=(), reminders=()) -> str:
    reply = composer_plan.answer(Ctx(question=question, notes=list(notes), now=NOW, reminders=list(reminders), goals=[]))
    return reply.text if reply else ""


@pytest.mark.parametrize("question", AGENDA)
def test_an_empty_day_is_nothing_planned_with_the_next_thing(question):
    text = _answer(question, notes=[DENTIST])
    assert text.startswith("Nothing is planned for today."), text
    assert "Dentist" in text and "15 December" in text, text
    assert "wrote" not in text, text


@pytest.mark.parametrize("question", AGENDA)
def test_a_reminder_due_today_is_the_agenda(question):
    due = {"text": "Call the plumber", "due_at": datetime(2026, 12, 12, 15, 0), "done": False}
    text = _answer(question, notes=[DENTIST], reminders=[due])
    assert "Call the plumber" in text and "Nothing is planned" not in text, text


@pytest.mark.parametrize("question", ["what's happening tomorrow", "what's on tomorrow"])
def test_a_day_ahead_is_planned_too(question):
    text = _answer(question, notes=[DENTIST])
    assert text.startswith("Nothing is planned for tomorrow."), text
    assert "Dentist" in text, text


def test_an_empty_notebook_says_only_nothing_planned():
    assert _answer("What's on today?") == "Nothing is planned for today."


@pytest.mark.parametrize("question", ["what did I write today", "what is due today", "anything due today"])
def test_the_written_and_due_asks_stay_their_own(question):
    """What was written is the recall's; "due" is the reminders path's own empty line."""
    assert _answer(question, notes=[DENTIST]) == ""


def _ask(client, question: str, history=()) -> str:
    body = {"question": question, "history": list(history), "answer_from": "notes", "use_tools": False}
    text = ""
    with client.stream("POST", "/chat/stream", json=body) as response:
        assert response.status_code == 200
        for line in response.iter_lines():
            if line.strip() and (event := json.loads(line))["type"] == "answer":
                text += event.get("delta", "")
    return text


@pytest.fixture()
def notebook(session, monkeypatch):
    pin_clock(monkeypatch, datetime(2026, 12, 12, 10, 0, tzinfo=timezone.utc))
    old = manager.create_entry(session, "Gym: squats 80 kg for 5.", "Fitness", ["gym"])
    old.created_at = datetime(2026, 11, 11, 9, 0)
    manager.create_entry(session, DENTIST["content"], "Health", ["dentist"]).created_at = datetime(2026, 11, 11, 9, 5)
    session.commit()


def test_whats_on_today_after_a_greeting_is_the_agenda(client, notebook):
    history = [{"question": "whatsupp", "answer": "Hey. I'm all ears, what's on your mind?"}]
    text = _ask(client, "What's on today?", history)
    assert text.startswith("Nothing is planned for today."), text
    assert "Dentist" in text and "wrote nothing" not in text, text


def test_what_did_i_write_today_is_still_what_was_written(client, notebook):
    text = _ask(client, "what did I write today")
    assert "today" in text.lower() and "planned" not in text, text


def test_the_numbers_fold_is_an_answer_fold_not_a_boxed_bar():
    """A bare summary took the boxed control look (07-whiteboard-misc.css): a
    tinted 33px bar with a hairline under a chart in Chat. The answer folds'
    own disclosure is `.fold-summary`, flat and muted, a rule in a later layer than the boxed one."""
    from pathlib import Path

    from tests._app_js import frontend_text

    js = frontend_text("ask-chart.js")
    table = js[js.index("function askChartTable"):]
    assert 'summary.className = "fold-summary";' in table[:table.index("The numbers") + 40]
    css = Path(__file__).resolve().parents[1] / "frontend" / "css"
    boxed = (css / "07-whiteboard-misc.css").read_text(encoding="utf-8")
    assert "@layer base {\nsummary {\n" in boxed
    own = (css / "02-chat-graph.css").read_text(encoding="utf-8").split("\n.fold-summary {", 1)[1].split("}", 1)[0]
    assert "background: none;" in own and "border: 0;" in own
