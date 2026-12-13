"""Answer layouts, lane L (L-chat-638 to 641): the statistics tiles are kept with the saved turn; a records answer
sends its block once; a message of two asks fills both layouts; the cards replace the list in words."""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from tessellate.ai import answer_layout
from tessellate.api import chat_layout
from tessellate.api.conversation_drawn import panels_field
from tessellate.entry import manager
from tests._app_js import frontend_text
from tests._clock import pin_clock
from tests.test_composer_route_688 import _ask


def test_a_saved_turn_keeps_the_statistics_marker_and_nothing_else():
    kept = panels_field([{"type": "panel", "panel": "statistics", "onclick": "x"}, {"panel": "calculator", "input": "2+2"}])
    assert kept == {"panels": [{"type": "panel", "panel": "statistics"}]}


def test_the_stream_keeps_the_statistics_panel_with_the_turn():
    assert 'event.panel === "statistics"' in frontend_text("chat-turn-stream.js").split("onPanel:")[1].split("\n")[0]


# --- L-chat-639: split multi-part answers and model answers fill the layouts ------------------------

NOW = datetime(2026, 12, 13, 9, 0)


@pytest.fixture()
def clock(monkeypatch):
    pin_clock(monkeypatch, NOW)


@pytest.fixture()
def fourteen(session):
    for day in range(14):
        entry = manager.create_entry(session, f"# Topic {day}\n\nSome words about topic {day} " + "and more " * day)
        entry.created_at = entry.updated_at = NOW - timedelta(days=30 - day)
    session.commit()


def _panels(out: dict) -> list[str]:
    return [p["panel"] if p["panel"] != "layout" else p["layout"]["kind"] for p in out.get("panel", [])]


TWO = "what are my notebook statistics and can you show me the last 12 notes I wrote"


def test_a_records_answer_sends_its_layout_once(client, clock, fourteen):
    """The records reader's own events carry the block; the turn's end did not send it a second time."""
    out = _ask(client, "can you show me the last 12 notes I wrote", use_tools=False)
    assert _panels(out) == ["cards"]


@pytest.mark.parametrize("model", [False, True], ids=["model-off", "model-on"])
def test_a_message_of_two_asks_fills_the_layouts_in_order(client, clock, fourteen, fake_ollama, model):
    out = _ask(client, TWO, use_tools=False, notes_only=not model)
    assert _panels(out) == ["statistics", "cards"]


# --- L-chat-641: the cards replace the list in words ---------------------------------------------------


def test_a_last_n_notes_answer_is_a_one_line_lead_when_the_cards_draw(client, clock, fourteen):
    out = _ask(client, "show me the last 12 notes I wrote", use_tools=False)
    assert _panels(out) == ["cards"]
    [final] = out["answer_final"]
    assert final["text"].startswith("Your twelve newest notes") and "\n" not in final["text"] and "#/notes/" not in final["text"]


def test_a_records_list_comes_down_to_its_lead_too(client, clock, fourteen):
    out = _ask(client, "can you show me the last 12 notes I wrote", use_tools=False)
    assert _panels(out) == ["cards"]
    [final] = out["answer_final"]
    assert "\n" not in final["text"] and "#/notes/" not in final["text"]


def test_the_lead_is_kept_only_for_a_plain_list_the_cards_cover():
    cards = answer_layout.cards("2 notes", [{"id": 3, "title": "A"}, {"id": 4, "title": "B"}])
    said = "Your two newest notes:\n\n- [**A**](#/notes/3) (1 Dec)\n- [**B**](#/notes/4) (30 Nov)"
    assert chat_layout.lead(cards, said) == "Your two newest notes:"
    #: A note the cards do not hold, prose after the list, or a block that is not cards: the words stay whole.
    assert chat_layout.lead(cards, said + "\n- [**C**](#/notes/9)") is None
    assert chat_layout.lead(cards, said + "\n\nThat is all of them.") is None
    assert chat_layout.lead(answer_layout.tiles("t", [{"label": "a", "value": 1}]), said) is None
    assert chat_layout.lead(None, said) is None


# --- L-chat-640: a date question as a timeline, one note's facts as a record -----------------------------

from tests import _seed_composer_1212 as seeded  # noqa: E402


@pytest.fixture()
def notebook(session, monkeypatch):
    pin_clock(monkeypatch, seeded.NOW)
    return seeded.seed(session)


def _one(out: dict) -> dict:
    [block] = [p["layout"] for p in out.get("panel", []) if p["panel"] == "layout"]
    return block


def test_a_date_window_is_a_timeline_of_the_notes_it_names_by_day(client, notebook):
    block = _one(_ask(client, "what did I write between 1 and 10 december", use_tools=False))
    assert block["kind"] == "timeline" and block["title"] == "6 notes"
    days = [i["at"] for i in block["items"]]
    assert days == sorted(days) and days[0] == "2026-12-01" and days[-1] == "2026-12-10"
    assert notebook["Project sync"] in [i["id"] for i in block["items"]]
    assert all(isinstance(i["id"], int) and i["label"] for i in block["items"])


def test_a_named_note_is_a_record_of_its_facts(client, notebook):
    block = _one(_ask(client, "show me the project sync note", use_tools=False))
    assert block["kind"] == "record" and block["title"] == "Project sync" and block["id"] == notebook["Project sync"]
    fields = {f["label"]: f["value"] for f in block["fields"]}
    assert fields["Written"] == "9 December 2026" and fields["Category"] == "Work" and fields["Tags"] == "meetings"
    assert isinstance(fields["Words"], int) and fields["Words"] > 5


@pytest.mark.parametrize("question", ["what did I write between 1 and 10 december", "show me the project sync note"])
def test_the_timeline_and_the_record_are_the_same_with_a_model_on(client, notebook, fake_ollama, question):
    off = _ask(client, question, use_tools=False)
    on = _ask(client, question, use_tools=False, notes_only=False)
    assert _one(on) == _one(off)


def test_one_note_or_a_question_without_a_window_carries_neither(client, notebook):
    assert [p["panel"] for p in _ask(client, "when is the dentist", use_tools=False).get("panel", [])] == []
    assert [p["panel"] for p in _ask(client, "what did I write on 20 november", use_tools=False).get("panel", [])] == []


def test_a_note_open_in_the_page_is_asked_about_not_drawn_as_a_record(client, notebook):
    out = _ask(client, "what is in this note", use_tools=False, open_note_id=notebook["Project sync"])
    assert "record" not in [p["layout"]["kind"] for p in out.get("panel", []) if p["panel"] == "layout"]


def test_chat_page_takes_the_final_text_of_an_answer():
    # Without this the one-line lead never reached Chat: the words stayed long.
    stream = frontend_text("chat-turn-stream.js")
    agent = frontend_text("chat-turn-agent.js")
    assert "onAnswerFinal: (event) => event.text && timeline.hasAnswer() && timeline.replaceAnswer(event.text)" in stream
    assert agent.count("replaceAnswer(markdown) {") == 1, "one replaceAnswer: a second would shadow the editing one"
