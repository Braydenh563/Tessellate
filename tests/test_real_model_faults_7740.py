"""What a real model's runs found in the question reader (L-chat-7740): each is checked in what the model is handed.

The notes are the ones those runs used (`test_chat_model_evals.OWN_NOTES`)."""

from __future__ import annotations

import json
import time
from types import SimpleNamespace

import pytest

from tessellate.ai import composer_money, fact_check, general_ask, librarian, whole_answer
from tessellate.ai.recognise_questions import asked_gap
from tessellate.ai.ollama_client import OllamaError
from tessellate.core import deadline, jobs
from tests._clock import pin_clock
from tests.fakes import FakeOllama
from tests.test_chat_model_evals import OWN_NOTES


@pytest.fixture
def handed(ai_client, fake_ollama, monkeypatch):
    """Asks one question of the notebook and returns every word the model was sent."""
    import datetime as dt

    for note in OWN_NOTES:
        saved = ai_client.post("/entries", json={"content": note})
        assert saved.status_code < 300
    pin_clock(monkeypatch, dt.datetime(2026, 12, 26, 9, 0))

    def ask(question: str, **more) -> str:
        before = len(fake_ollama.chat_calls)
        said = ai_client.post("/chat/stream", json={"question": question, "use_tools": False, "answer_from": "model", **more})
        assert said.status_code == 200
        ask.events = [json.loads(line) for line in said.text.splitlines() if line.strip()]
        return "\n".join(str(m["content"]) for call in fake_ollama.chat_calls[before:] for m in call)

    return ask


@pytest.mark.parametrize("ask", ["how much did I pay Sam", "how much have I paid Sam", "what did I pay Sam for the tap"])
def test_what_a_named_person_was_paid_is_read_from_the_note_on_them(handed, ask):
    sent = handed(ask)
    #: The app reads "charged 85 pounds" as money paid and hands over the sum with its note.
    assert "You paid Sam £85" in sent and "going by Plumber" in sent, sent[-600:]
    assert "210 cm" not in sent and "1150 pounds" not in sent, "a sofa and the rent say nothing of Sam"


@pytest.mark.parametrize("ask", ["how much did I spend in March?", "how much did I spend at Tesco and on petrol?", "what did I pay in March"])
def test_a_month_or_a_shop_is_nobody_who_was_paid(ask):
    from types import SimpleNamespace

    from tessellate.ai import relevance

    assert relevance.holding_names(ask, [SimpleNamespace(id=1, content="Paid £5 for the March newsletter at Tesco", tags="", title="")]) == []


@pytest.mark.parametrize("ask", ["how much did I pay Sam", "what did Sam charge", "how much do I owe Sam"])
def test_the_one_who_was_paid_is_named(ask):
    from types import SimpleNamespace

    from tessellate.ai import relevance

    sam, rent = (SimpleNamespace(id=i, content=text, tags="", title="") for i, text in enumerate(["Sam fixed the tap, 85", "Rent 1150"]))
    assert relevance.holding_names(ask, [sam, rent]) == [sam]


def test_a_cut_inside_code_closes_the_block(app_state, clock):
    from tessellate.core import deps

    code = "Like this.\n\n```python\ndef f(x):\n    return x\ndef g(y):\n    ret"
    said, _ = librarian.converse("teach me functions", "general", deps.get_model_manager(), _Writes([code], clock, False))
    assert said.split(whole_answer.CUT)[0].count("```") == 2


@pytest.mark.parametrize(("ask", "said"), [("how many weeks until the wedding", "24 weeks (168 days)"), ("how many days until the wedding", "168 days")])
def test_a_countdown_is_handed_over_in_the_unit_asked(handed, ask, said):
    sent = handed(ask)
    assert said in sent and "12 June 2027" in sent, sent[-600:]


def test_the_route_with_no_stream_is_told_the_weeks_too(handed, ai_client, fake_ollama):
    ai_client.post("/chat", json={"question": "how many weeks until the wedding", "use_tools": False})
    assert "in 24 weeks (168 days)" in str(fake_ollama.chat_calls[-1])


def test_months_until_are_months_and_a_part_week_is_its_days():
    import datetime as dt

    today = dt.date(2026, 12, 26)
    assert asked_gap("how many months until the wedding", dt.date(2027, 6, 12), today).startswith("5 months and 17 days")
    assert asked_gap("how many weeks since the boiler", dt.date(2026, 11, 2), today) == "7 weeks and 5 days (54 days)"
    assert asked_gap("how many weeks until it", dt.date(2027, 1, 2), today) == "1 week (7 days)"
    assert asked_gap("when is the wedding", dt.date(2027, 6, 12), today) == "168 days"


def test_more_of_a_lesson_brings_no_note_that_is_not_on_it(handed):
    first = "teach me the quadratic equation"
    sent = handed("tell me more", history=[{"question": first, "answer": "It is solved by a formula."}])
    assert not any(note.split("\n\n")[1] in sent for note in OWN_NOTES), sent[-600:]


# --- an answer the route's clock cut -----------------------------------------------------------------------------------

@pytest.fixture
def clock():
    held = deadline.Deadline()
    token = deadline._current.set(held)
    yield held
    deadline._current.reset(token)


class _Writes(FakeOllama):
    """Writes `words`, then is cut by the route's clock: the stream ends short, or breaks when `breaks`."""

    def __init__(self, words, clock, breaks):  # noqa: ANN001
        super().__init__()
        self.words, self.clock, self.breaks = words, clock, breaks

    def chat_stream(self, *args, **kwargs):  # noqa: ANN002, ANN003, ANN201
        for word in self.words:
            yield {"content_delta": word}
        self.clock.run_out(60.0)
        if self.breaks:
            raise OllamaError("connection closed")


@pytest.mark.parametrize("breaks", [True, False])
def test_what_was_written_before_the_cut_is_kept(app_state, clock, breaks):
    from tessellate.core import deps

    said, _ = librarian.converse("teach me tides", "general", deps.get_model_manager(), _Writes(["The moon ", "pulls the sea."], clock, breaks))
    assert said.startswith("The moon pulls the sea.") and whole_answer.CUT in said and librarian.is_apology(said), "half an answer is shown and not stored as the week's digest"
    assert any(mark in said for mark in general_ask.MARKS)


@pytest.mark.parametrize("breaks", [True, False])
@pytest.mark.parametrize("kind", ["general", "smalltalk"])
def test_nothing_written_before_the_cut_is_said_so(app_state, clock, breaks, kind):
    from tessellate.core import deps

    said, _ = librarian.converse("hello", kind, deps.get_model_manager(), _Writes([], clock, breaks))
    assert "60 seconds" in said and "isn't running" not in said and librarian.is_apology(said)


def test_go_on_after_the_cut_asks_for_the_rest():
    from tessellate.ai import composer_dialogue

    assert "go on" in whole_answer.CUT and composer_dialogue.asks_more("go on")
    assert not composer_dialogue.asks_more("teach me tides")


def _run_guard(monkeypatch, writing: bool) -> list[float]:
    """The waits the route's clock asks for, each fired at once; `writing` keeps words arriving."""
    import asyncio
    from types import SimpleNamespace

    waits, fire = [], []

    class _Timer:
        def cancel(self) -> None: ...

    def timer(seconds, fn, *args):  # noqa: ANN001, ANN002, ANN202
        waits.append(seconds)
        fire.append(lambda: fn(*args))
        return _Timer()

    monkeypatch.setattr(jobs, "timer", timer)

    async def go() -> None:
        async def here() -> bool:
            return False

        request = SimpleNamespace(
            scope={"route": SimpleNamespace(path="/chat")}, method="POST", url=SimpleNamespace(path="/chat"),
            state=SimpleNamespace(), is_disconnected=here,
        )
        held = deadline.guard(request)
        await anext(held)
        while fire:
            if writing:
                deadline.current().heard()
            fire.pop()()
        waits.append(deadline.ran_out())
        with pytest.raises(StopAsyncIteration):
            await anext(held)

    asyncio.run(go())
    return waits


def test_a_silent_model_is_cut_at_the_routes_limit(monkeypatch):
    assert _run_guard(monkeypatch, writing=False) == [60.0, 60.0]


def test_a_model_still_writing_is_let_finish_up_to_the_longest(monkeypatch):
    waits = _run_guard(monkeypatch, writing=True)
    assert waits[0] == 60.0 and set(waits[1:-1]) == {deadline.WRITING_GAP}
    assert waits[-1] == deadline.WRITING_SECONDS == sum(waits[:-1])


def test_a_model_gone_quiet_is_no_longer_writing(clock, monkeypatch):
    clock.heard()
    assert clock.is_writing()
    now = time.monotonic()
    monkeypatch.setattr(deadline.time, "monotonic", lambda: now + deadline.WRITING_GAP + 1)
    assert not clock.is_writing()


def test_a_hello_is_asked_for_as_a_whole_sentence():
    assert "whole sentence" in librarian.CONVERSATIONAL


def test_a_background_calls_flag_can_be_asked_about_its_clock():
    with deadline.background():
        deadline.current().heard()
        assert deadline.ran_out() is None and deadline.current().is_writing()


PAID = "You paid £85, going by Plumber."
UNTOLD = "Your notes hold amounts, but I could not tell which were spent on the new tyres."


@pytest.mark.parametrize(("facts", "said", "kept"), [
    (PAID, "You paid Sam £85, going by your Plumber note.", True),
    (PAID, "Based on the app's logic, you paid £85.", False),
    (PAID, "You paid £85. The notes don't mention Sam directly, but the link is clear.", False),
    (PAID, "You paid £85 for a service, but there is no mention of Sam at all.", False),
    (PAID, "You paid the plumber £85, so I can't tell you what went to Sam.", False),
    (PAID, "You paid £85; the note doesn't say what day.", True),
    ("The app launch is on 3 March.", "The app has its launch on 3 March.", True),
    ("Nothing is due this week.", "You're all clear this week.", True),
    (UNTOLD, "I can't tell from your notes which amounts were for the new tyres.", True),
    (UNTOLD, "The app has already worked out exactly how much you paid for the new tyres.", False),
    (UNTOLD, "It is in the data block.", False),
    (UNTOLD, "Your notes say how much the new tyres were.", False),
    ("You have 2 reminders due.\n- Update the app\n- Block the calendar", "You have 2 reminders due, the first to update the app.", True),
])
def test_the_apps_line_stands_when_the_model_talks_round_it(facts, said, kept):
    """A 2B model's replies to "how much did I pay for the new tyres" and "... Sam", with every figure in them right."""
    assert fact_check.keeps(said, facts, "how much did I pay Sam for the new tyres", {}, False) is kept


@pytest.mark.parametrize(("note", "ask", "payee"), [
    ("Sam fixed the tap and charged £85.", "how much did I pay Sam", "Sam "), ("Paid Sam £85.", "how much did I pay Sam", "Sam "),
    ("Took Sam to the vet, they charged £85.", "how much did I pay for Sam", ""), ("Kennel for Rex charged £60.", "how much did I spend on Rex", ""),
    ("Sam and I were charged £40 for dinner.", "how much did I pay for Sam", ""), ("Sam's dentist charged me £85.", "how much did I spend on Sam's dentist", ""),
])
def test_only_the_one_who_was_paid_is_named_as_paid(note, ask, payee):
    assert composer_money._payee(ask, SimpleNamespace(sentence=SimpleNamespace(text=note))) == payee


def test_the_apps_line_that_it_has_no_forecast_stands(ai_client, fake_ollama):
    ai_client.post("/entries", json={"content": "Water the fern."})
    said = [json.loads(line) for line in ai_client.post("/chat/stream", json={"question": "what's the weather this week"}).text.splitlines() if line.strip()]
    assert not [e for e in said if e["type"] == "answer_final"], "the app's own line is no model's prose to check"
