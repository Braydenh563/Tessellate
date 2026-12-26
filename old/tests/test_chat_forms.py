"""Forms in chat answers (L-chat-2239): the spec, its values and the steps a submit runs."""

from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.ai import forms

NOW = datetime(2026, 11, 10, 8, 0)  # a Tuesday


def _spec(**field):
    field = {"name": "a", "type": "text", "label": "A", **field}
    return {"kind": "ask", "title": "T", "submit": "Send", "fields": [field]}


@pytest.mark.parametrize("kind", forms.TYPES)
def test_every_type_validates(kind):
    extra = {"options": [{"value": "x", "label": "X"}]} if kind in ("choice", "multi_choice") else {}
    assert forms.check(_spec(type=kind, **extra))["fields"][0]["type"] == kind


@pytest.mark.parametrize(
    "bad",
    [
        _spec(type="html"),
        _spec(name="A b"),
        _spec(label=""),
        _spec(type="choice"),
        {"kind": "ask", "title": "T", "submit": "Send", "fields": []},
        {"kind": "run", "title": "T", "submit": "Send", "fields": [{"name": "a", "type": "text", "label": "A"}]},
        {**_spec(), "fields": _spec()["fields"] * 2},
        "<form>",
    ],
)
def test_bad_specs_are_refused(bad):
    with pytest.raises(forms.Refused):
        forms.check(bad)


def test_only_known_keys_survive():
    spec = forms.check({**_spec(onclick="x()", html="<b>"), "script": "y"})
    assert set(spec) == {"kind", "title", "submit", "fields"}
    assert set(spec["fields"][0]) == {"name", "type", "label"}


@pytest.mark.parametrize(
    ("field", "good", "bad"),
    [
        ({"type": "date"}, "2026-11-12", "2026-02-31"),
        ({"type": "time"}, "09:30", "25:00"),
        ({"type": "number"}, "3.5", "three"),
        ({"type": "checkbox"}, True, "yes"),
        ({"type": "choice", "options": [{"value": "x", "label": "X"}]}, "x", "y"),
        ({"type": "multi_choice", "options": [{"value": "x", "label": "X"}]}, ["x"], ["y"]),
        ({"type": "text"}, "hi", ["hi"]),
    ],
)
def test_values_are_checked_by_type(field, good, bad):
    spec = forms.check(_spec(**field))
    assert forms.values(spec, {"a": good})["a"] not in (None, "")
    with pytest.raises(forms.Refused):
        forms.values(spec, {"a": bad})


def test_values_refuse_unknown_names_and_missing_required():
    spec = forms.check(_spec(required=True))
    with pytest.raises(forms.Refused):
        forms.values(spec, {"b": "1"})
    with pytest.raises(forms.Refused):
        forms.values(spec, {"a": "  "})


def test_plan_week_makes_a_reminder_per_chosen_day_and_a_week_note():
    card = forms.plan_week([("Call Sam", 4), ("Buy milk", None)], [datetime(2026, 11, 11).date()], "this week")
    steps = forms.steps(card, forms.values(card["form"], {"day_0": "2026-11-11", "time_0": "14:00", "week_note": True}), NOW)
    assert [s["name"] for s in steps] == ["set_reminder", "create_note"]
    assert steps[0]["arguments"] == {"text": "Call Sam", "due_at": "2026-11-11T14:00:00", "note_id": 4}
    assert "- [ ] Call Sam (Wed 11 Nov, 14:00)" in steps[1]["arguments"]["content"]


def test_plan_week_with_nothing_chosen_runs_nothing():
    card = forms.plan_week([("Call Sam", 4)], [datetime(2026, 11, 11).date()], "this week")
    with pytest.raises(forms.Refused):
        forms.steps(card, forms.values(card["form"], {"week_note": False}), NOW)


def test_due_form_completes_and_snoozes():
    rows = [("Pay rent", 7, datetime(2026, 11, 9, 9, 0)), ("Water plants", 8, datetime(2026, 11, 10, 18, 0))]
    card = forms.due(rows)
    steps = forms.steps(card, forms.values(card["form"], {"item_0": "done", "item_1": "tomorrow"}), NOW)
    assert steps == [
        {"name": "complete_reminder", "arguments": {"reminder_id": 7, "done": True}},
        {"name": "snooze_reminder", "arguments": {"reminder_id": 8, "due_at": "2026-11-11T18:00:00", "was": "2026-11-10T18:00:00"}},
    ]


def test_an_ask_form_says_its_answers_and_runs_nothing():
    spec = forms.check(_spec(label="Name"))
    card = {"form": spec}
    clean = forms.values(spec, {"a": "Sam"})
    assert forms.steps(card, clean, NOW) == []
    assert forms.said(spec, clean) == "T\n- Name: Sam"


def _park(card):
    from tessellate.ai import consent_store

    return consent_store.park({"label": card["form"]["title"], "steps": [], "skipped": [], **card})


def test_submit_runs_the_act_once(client):
    card = forms.plan_week([("Call Sam", None)], [datetime(2030, 1, 2).date()], "this week")
    key = _park(card)
    bad = client.post("/chat/form/submit", json={"consent_id": key, "values": {"day_0": "nope"}})
    assert bad.status_code == 400
    sent = {"consent_id": key, "values": {"day_0": "2030-01-02", "time_0": "10:00", "week_note": True}}
    done = client.post("/chat/form/submit", json=sent)
    assert done.status_code == 200, done.text
    assert done.json()["ok"] and done.json()["undo"] and done.json()["reply"] == ""
    reminders = client.get("/reminders").json()
    assert [r["text"] for r in reminders] == ["Call Sam"]
    again = client.post("/chat/form/submit", json=sent)
    assert again.status_code == 409


def test_submit_of_an_ask_form_hands_the_words_back(client):
    key = _park({"form": forms.check(_spec(label="Name"))})
    done = client.post("/chat/form/submit", json={"consent_id": key, "values": {"a": "Sam"}}).json()
    assert done["reply"] == "T\n- Name: Sam" and done["undo"] == []


def test_a_typed_yes_leaves_the_form_open(client):
    """A yes picks nothing, so it must not spend the form the person is about to fill in."""
    from tessellate.api import chat_agent

    key = _park({"form": forms.check(_spec(label="Name"))})
    events = chat_agent.consent_events(None, {"id": key, "label": "T", "verdict": "yes"})
    assert [e["type"] for e in events] == ["answer"] and "press Send" in events[0]["delta"]
    sent = client.post("/chat/form/submit", json={"consent_id": key, "values": {"a": "Sam"}})
    assert sent.status_code == 200


def test_submit_needs_a_parked_form(client):
    answer = client.post("/chat/form/submit", json={"consent_id": "nothing", "values": {}})
    assert answer.status_code == 409


def _asked(client, question):
    import json

    lines = client.post("/chat/stream", json={"question": question}).text.splitlines()
    return [e for e in map(json.loads, filter(None, lines)) if e.get("form")]


def test_plan_my_week_offers_a_day_per_open_task(client):
    client.post("/entries", json={"content": "# Jobs\n\n- [ ] Fix the gate\n- [ ] Order paint"})
    (card,) = _asked(client, "Plan my week")
    assert card["form"]["kind"] == "plan_week" and card["consent_id"]
    assert [f["group"] for f in card["form"]["fields"] if f["type"] == "time"] == ["Fix the gate", "Order paint"]


def test_a_due_answer_offers_done_or_snooze(client):
    from tessellate.core.database import Reminder
    from tessellate.core.deps import get_session

    session = next(get_session())
    session.add(Reminder(text="Pay rent", due_at=datetime(2020, 1, 1, 9, 0)))
    session.commit()
    (card,) = _asked(client, "What is overdue?")
    assert card["form"]["kind"] == "due"
    assert [f["label"] for f in card["form"]["fields"]] == ["Pay rent"]


def test_a_saved_turn_keeps_the_form_and_drops_one_that_fails_the_check():
    from tessellate.api.routes_conversations import _saved_acts

    kept, bad = _saved_acts(
        [
            {"type": "act", "label": "T", "consent_id": "a", "form": _spec()},
            {"type": "act", "label": "T", "consent_id": "b", "form": {"kind": "run", "fields": []}},
        ]
    )
    assert kept["form"]["fields"][0]["name"] == "a" and kept["consent_id"] == "a"
    assert "form" not in bad and "consent_id" not in bad
