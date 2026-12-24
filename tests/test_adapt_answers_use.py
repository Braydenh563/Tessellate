"""Answer defaults and reminder times in use (L-chat-2238): chat learns them, Adapt to me shows and undoes them."""

from __future__ import annotations

from datetime import timedelta

import pytest

from tessellate.ai import adapt, adapt_answers, chat_directives
from tessellate.core import deps
from tessellate.core.database import utcnow
from tests._clock import SUITE_NOW, pin_clock
from tests.test_chat_directives import _ask, _asks

UNDO = "Undo that default"


def _dir():
    return deps.get_config().data_dir


def _three(client, words="shorter answers"):
    return [_ask(client, words) for _ in range(3)][-1]


def test_three_alike_asks_move_the_default_and_say_so_once(client):
    for _ in range(2):
        out = _ask(client, "shorter answers")
        assert UNDO not in _asks(out)
    out = _ask(client, "shorter answers")
    assert "from now on" in out["text"] and UNDO in _asks(out)
    assert adapt_answers.default_style(_dir()) == "shorter"
    assert UNDO not in _asks(_ask(client, "shorter answers"))


def test_undo_that_default(client):
    _three(client, "more detail please")
    assert adapt_answers.default_style(_dir()) == "longer"
    out = _ask(client, UNDO)
    assert adapt_answers.default_style(_dir()) is None and "normal" in out["text"]


def test_the_learned_default_applies_to_a_new_chat_and_normal_length_clears_it(client):
    from tessellate.ai import chat_directives as cd

    _three(client)
    assert "brief" in cd.begin("what did I plant", []).keys
    assert "brief" not in cd.begin("what did I plant", [], private=True).keys
    _ask(client, "normal length answers")
    assert adapt_answers.default_style(_dir()) is None


def test_private_and_switched_off_learn_nothing(client):
    for _ in range(3):
        _ask(client, "shorter answers", private=True)
    assert adapt_answers.default_style(_dir()) is None
    adapt.set_on(False)
    _three(client)
    adapt.set_on(True)
    assert adapt_answers.default_style(_dir()) is None


def test_adapt_page_lists_removes_and_undoes(client):
    from tessellate.ai import chat_directives as cd

    _three(client, "use plain words")
    source = next(s for s in client.get("/adapt").json()["sources"] if s["id"] == "answers")
    assert source["items"][0]["id"] == "style" and "plainer" in source["items"][0]["text"]
    token = client.delete("/adapt/answers/style").json()["undo"]
    assert "plain" not in cd.begin("hello there", []).keys
    client.post(f"/adapt/undo/{token}")
    assert "plain" in cd.begin("hello there", []).keys
    got = client.post("/adapt/answers/reset").json()
    assert got["changed"] == 1
    assert adapt_answers.default_style(_dir()) is None


def test_reminder_times_learned_from_done_and_snooze(client, monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)
    due = (utcnow() + timedelta(days=1)).isoformat()
    made = [client.post("/reminders", json={"text": f"r{i}", "due_at": due}).json()["id"] for i in range(4)]
    got = client.get("/adapt/reminder-hours").json()
    assert got == {"hours": []}
    hour = (utcnow() + timedelta(minutes=60)).hour
    for rid in made[:3]:
        done = client.post(f"/reminders/{rid}/complete?tz_offset_minutes=60")
        assert done.status_code == 200
    got = client.get("/adapt/reminder-hours").json()
    assert got == {"hours": [hour]}
    later = (utcnow() + timedelta(days=2)).isoformat()
    body = {"due_at": later, "restore": True, "snoozed": True}
    put = client.put(f"/reminders/{made[3]}?tz_offset_minutes=60", json=body)
    assert put.status_code == 200
    got = client.get("/adapt/reminder-hours").json()
    assert got == {"hours": []}


def test_the_ask_that_moves_the_default_does_not_also_ask_for_how_long(client):
    out = _three(client, "make your answers shorter")
    assert "from now on" in out["text"], out["text"]
    assert "or always?" not in out["text"] and "until you say stop" not in out["text"], out["text"]
    assert UNDO in _asks(out) and not set(chat_directives.CHOICES) & set(_asks(out))
    first = _ask(client, "I want longer answers")
    assert "until you say stop. Just this chat, or always?" in first["text"]


def test_a_plain_ask_for_the_length_of_answers_is_not_a_search():
    for words in ("make your answers shorter", "Make answers shorter", "make your replies shorter please", "I want shorter answers",
                  "can you make your answers shorter?", "I'd like shorter answers"):
        assert chat_directives.begin(words, []).held == ["brief"], words
    for words in ("make the report shorter", "make my notes shorter", "why are exam answers short", "answers shorter than a page"):
        assert not chat_directives.begin(words, []).held, words


def test_the_third_ask_that_moves_the_default_does_not_also_ask_which_chat(client):
    """L-general-3080: "Just this chat, or always?" and "from now on" were said in one turn."""
    from tessellate.ai import chat_directives as cd

    for _ in range(2):
        cd.begin("shorter answers please", [], learns=True)
    turn = cd.begin("shorter answers please", [], learns=True)
    said = turn.reply or turn.tail
    assert "from now on" in said and cd.ASK_LINE not in said
    assert not set(cd.CHOICES) & set(turn.asks)


@pytest.mark.parametrize(
    "said",
    [
        "make your answers shorter",
        "make your replies shorter please",
        "can you make your answers shorter",
        "keep your responses brief",
        "make your answers more formal",
        "make your answers longer",
        "make your answers more detailed",
        "make your answers simpler",
    ],
)
def test_make_your_answers_is_a_rule_not_a_search(said):
    """L-general-3080: the first message was answered from the notes."""
    from tessellate.ai import chat_directives as cd

    turn = cd.begin(said, [])
    assert turn.held and turn.reply
