"""L-chat-2239: a custom form, table or board from a sentence, and the model's own form."""

from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.ai import composer_forms, forms, tools

NOW = datetime(2026, 11, 10, 8, 0)


@pytest.mark.parametrize(
    ("ask", "kind", "labels"),
    [
        ("make me a form for a gym session with date, sets, notes", "record", ["Date", "Sets", "Notes"]),
        ("create a form for visitor sign in", "record", ["What", "Date", "Notes"]),
        ("make me a table with columns plant, height and date", "table", ["Plant", "Height", "Date"] * 3),
        ("make a board with columns to do, doing, done", "board", ["To do", "Doing", "Done"]),
    ],
)
def test_the_sentence_names_the_fields(ask, kind, labels):
    spec = composer_forms.asked(ask)
    assert spec["kind"] == kind
    assert [f["label"] for f in forms.check(spec)["fields"]] == labels


@pytest.mark.parametrize("ask", ["what form did I fill in", "make a board called Trips", "make a note with a form", "make me a table", "make a table of my reminders", "create a checklist for the kitchen: mop, dust"])
def test_other_sentences_are_left_alone(ask):
    assert composer_forms.asked(ask) is None


@pytest.mark.parametrize(
    ("ask", "values", "note"),
    [
        ("make a table with columns a, b", {"f0": "1", "f1": "2"}, "| A | B |\n| --- | --- |\n| 1 | 2 |"),
        ("make a board with columns to do, done", {"f0": "paint\nsand"}, "## To do\n\n- paint\n- sand\n\n## Done"),
        ("make a form for a run with date, distance", {"f1": "5"}, "- Distance: 5"),
    ],
)
def test_submit_saves_a_note(ask, values, note):
    spec = forms.check(composer_forms.asked(ask))
    step = forms.steps({"form": spec, "meta": {}}, forms.values(spec, values), NOW)
    assert step[0]["name"] == "create_note"
    assert note in step[0]["arguments"]["content"]


def test_an_empty_form_saves_nothing():
    spec = forms.check(composer_forms.asked("make a table with columns a, b"))
    with pytest.raises(forms.Refused):
        forms.steps({"form": spec, "meta": {}}, forms.values(spec, {}), NOW)


def test_the_composer_draws_the_card_and_saves_it(client):
    lines = client.post("/chat/stream", json={"question": "make me a form for a tent check with stove"}).text
    assert '"type": "act"' in lines and "Tent check" in lines
    import json

    card = next(e for e in (json.loads(line) for line in lines.splitlines() if line.startswith("{")) if e.get("form"))
    done = client.post("/chat/form/submit", json={"consent_id": card["consent_id"], "values": {"f0": "ok"}}).json()
    assert done["ok"] and "- Stove: ok" in client.get("/entries").text


def test_the_model_can_ask_with_a_form():
    event = tools.handoff_event("ask_user", {"question": "The booking", "fields": [{"label": "Day", "type": "date"}, {"label": "Room", "type": "choice", "options": ["A", "B"]}, "Notes"]})
    assert event["type"] == "act" and event["form"]["kind"] == "ask"
    assert [f["type"] for f in event["form"]["fields"]] == ["date", "choice", "text"]
    with pytest.raises(tools.ToolError):
        tools.handoff_event("ask_user", {"question": "x", "fields": [{"type": "text"}]})


def test_a_plain_question_still_asks_with_options():
    assert tools.handoff_event("ask_user", {"question": "Which?", "options": ["a", "b"]})["type"] == "ask"


def test_the_card_is_drawn_with_a_model_on_as_well(ai_client):
    """Ask gives a model no tool to draw one with: it answered from the notes, or said it could not."""
    for ask in ("make me a form for a run", "create a table for groceries with columns item, price and qty"):
        lines = ai_client.post("/chat/stream", json={"question": ask}).text
        assert '"form"' in lines and "Fill this in" in lines, (ask, lines[-400:])
