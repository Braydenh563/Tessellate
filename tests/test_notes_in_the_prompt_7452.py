"""A small model whose prompt already holds the note asked about answers from it, and looks only when it finds nothing
(L-chat-7452); a figure a note says in a word backs the same figure in an answer (L-chat-7454)."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from tessellate.ai import agent, capability, librarian, recognise_repeats
from tessellate.ai.agent_policy import LOOK_NUDGE
from tessellate.ai.agent_turn import _in_the_prompt, _notes_section
from tessellate.ai.source_check import Sources, unbacked_claims
from tessellate.ai.utilities import numbers_in_words
from tessellate.entry import manager

RUNNING = {"id": 1, "title": "Running", "content": "# Running\n\nTempo run on Tuesday, long run on Sunday."}
FERN = {"id": 2, "title": "Fern", "content": "# Fern\n\nWater it on Fridays."}
ASK = "what do my notes say about running"


class _Session:
    def rollback(self):
        return None

    def commit(self):
        return None


class _Models:
    def __init__(self, name):
        self.name = name

    def chat_model(self):
        return self.name


class _Said:
    """Replies in turn, keeping what each round was offered and sent."""

    def __init__(self, *replies):
        self.replies = list(replies)
        self.offered: list[set] = []
        self.sent: list[str] = []

    def chat_tools_stream(self, model, messages, offered, mode=None, **_):
        self.offered.append({t["function"]["name"] for t in offered or []})
        self.sent.append(str(messages[-1].get("content")))
        reply = self.replies.pop(0)
        yield {"final": reply if isinstance(reply, dict) else {"content": reply, "tool_calls": []}}


def _turn(ask, *replies, notes=(RUNNING, FERN), model="small-2b"):
    said = _Said(*replies)
    events = list(agent.run_agent(_Session(), ask, list(notes), _Models(model), said))
    return said, events


def test_a_small_model_answers_from_the_note_it_was_sent(app_state):
    said, events = _turn(ASK, "Tempo run on Tuesday, long run on Sunday.")
    assert said.offered == [set()], "round one is the answer, with no tool to read the note again"
    assert "".join(e.get("delta", "") for e in events if e.get("type") == "answer").startswith("Tempo run")


def test_an_answer_that_found_nothing_gets_the_tools(app_state):
    said, _events = _turn(ASK, "Your notes do not mention running.", "Tempo run on Tuesday.")
    assert len(said.offered) == 2 and said.offered[0] == set() and "search_notes" in said.offered[1]
    assert said.sent[1] == LOOK_NUDGE


def test_the_notebook_is_not_a_word_a_note_must_hold():
    assert _in_the_prompt("what does my notebook say about running", _went_out(RUNNING, FERN))
    assert _in_the_prompt("what have I written about running", _went_out(RUNNING, FERN))


def test_a_large_model_keeps_its_tools(app_state):
    said, _events = _turn(ASK, "Tempo run on Tuesday.", model="large-70b")
    assert "search_notes" in said.offered[0]


@pytest.mark.parametrize("ask", [
    "how many notes do I have about running", "what reminders do I have about running", "which tags are on my running note",
    "what did I say about running and about the dentist", "what is in the archive about running", "what is my running streak on the habit tracker",
    "what have I written about running this month", "what does my running document say", "search the web for running shoes", "add new shoes to my running note", "when is the dentist",
])
def test_another_job_keeps_its_tools(ask):
    assert not _in_the_prompt(ask, _went_out(RUNNING, FERN))


LONG = {"id": 3, "title": "Running times", "content": "Running. " + "word " * 120 + "Best 5k time 21:40"}
BEST = "what is my best running 5k time"


def _went_out(*notes, chars=9000):
    """The rows as `build_agent_messages` leaves them: what went out of each is on it."""
    rows = [dict(n) for n in notes]
    _notes_section(rows, SimpleNamespace(notes_chars=chars))
    return rows


def test_a_note_is_held_only_when_it_went_out_whole():
    assert _in_the_prompt(BEST, _went_out(LONG))
    assert not _in_the_prompt(BEST, _went_out({**LONG, "pinned": True})), "a pinned note goes out short"
    assert not _in_the_prompt(BEST, _went_out({**LONG, "connected": True})), "and so does a linked one"
    assert not _in_the_prompt(BEST, _went_out({**FERN, "content": "fern " * 150}, LONG, chars=900)), "the budget left it out"
    assert not _in_the_prompt(BEST, _went_out({**LONG, "content": LONG["content"] + " x" * librarian.MAX_NOTE_CHARS}, RUNNING))


DENTIST = "# Dentist\n\nCheck-up booked for 2027-01-21. Ask about the night guard."
NO_TIME = "The check-up is on 2027-01-21, but the note only gives the date, not a time."


@pytest.mark.parametrize(("others", "rounds"), [((), 1), (("# Rent\n\nDue on the first.",), 1), (("# Teeth\n\nThe dentist opens at nine.",), 2)])
def test_it_looks_only_for_a_note_it_has_not_read(session, others, rounds):
    """The app searches first: a 2B model looked for 120 s and four rounds with the one note on the dentist in its prompt."""
    held = [manager.create_entry(session, DENTIST)]
    for text in others:
        manager.create_entry(session, text)
    session.commit()
    said = _Said(NO_TIME, "At nine.")
    rows = [{"id": e.id, "title": "Dentist", "content": DENTIST} for e in held]
    list(agent.run_agent(session, "when is the dentist", rows, _Models("small-2b"), said))
    assert len(said.offered) == rounds


def test_a_note_that_was_cut_is_still_to_be_read(session):
    whole = manager.create_entry(session, "# Running\n\nTempo run on Tuesday.")
    cut = manager.create_entry(session, "# Running times\n\nRunning. " + "word " * 120 + "Best 5k time 21:40")
    session.commit()
    said = _Said("Tempo run on Tuesday, but your notes don't say your best time.", "21:40.")
    rows = [{"id": e.id, "title": "Running", "content": e.content, "pinned": e is cut} for e in (whole, cut)]
    list(agent.run_agent(session, ASK, rows, _Models("small-2b"), said))
    assert len(said.offered) == 2


@pytest.mark.parametrize("short", [
    "Your notes mention tempo runs on Tuesday, but nothing about your best time.", "The provided notes only contain the Tuesday run.",
    "Tempo run on Tuesday. Your notes don't say how far.", "You ran on Tuesday, but not your best time.", "I can't tell your best time.",
])
def test_an_answer_that_says_what_it_lacks_looks_too(app_state, short):
    said, _events = _turn(ASK, short, "Tempo run on Tuesday.")
    assert len(said.offered) == 2 and "search_notes" in said.offered[1]


def test_a_figure_the_note_says_in_a_word_is_backed_and_an_invented_one_is_not():
    noted = Sources(["Race day is the fourteenth, carnival starts at eight, back on the twenty-seventh"])
    assert unbacked_claims("Race day is the 14th and carnival starts at 8 AM.", noted) == []
    assert unbacked_claims("Back on the 27th.", noted) == []
    assert unbacked_claims("It is 26 miles.", noted) == ["26"]


@pytest.mark.parametrize("note", ["Give me a second.", "First, buy milk.", "No one knows.", "One of them called.", "The office is on the third floor."])
def test_an_everyday_word_is_no_figure(note):
    assert numbers_in_words(note) == set()


def test_a_moment_backs_no_distance():
    assert unbacked_claims("You ran 2 miles.", Sources(["Give me a second."])) == ["2"]


@pytest.mark.parametrize("said, day", [("pay card monthly on the fifteenth", "15"), ("staff lunch monthly on the fifteenth floor", None)])
def test_a_floor_is_no_day_of_the_month(said, day):
    found = recognise_repeats._rx("month_day").search(said)
    assert bool(found) is bool(day)


@pytest.mark.parametrize("note, day", [("Pay day is on the third.", "3"), ("Due the second.", "2"), ("Rent goes out on the first and bins on Friday", "1")])
def test_a_day_with_no_month_is_a_day(note, day):
    assert numbers_in_words(note) == {day}


def test_two_notes_that_each_hold_half_the_question_keep_the_tools():
    sister = {"id": 5, "title": "", "content": "Sister Anna birthday 3 May."}
    plumber = {"id": 6, "title": "", "content": "Plumber phone number 07700 900123."}
    assert not _in_the_prompt("what is my sister's phone number?", _went_out(sister, plumber))


def test_a_first_beside_its_month_is_a_day():
    assert numbers_in_words("rent on the first of the month, exam on May second") == {"1", "2"}


def test_numbers_in_words_reads_the_whole_word():
    assert numbers_in_words("the Twenty-first and the thirty first") == {"21", "31"}
    assert "14" in numbers_in_words("the fourteenth")


@pytest.mark.parametrize("ask, kind, week", [
    ("how are you doing today?", "smalltalk", False), ("teach me the quadratic equation", "general", False),
    ("what should I cook on friday", "general", True), ("ideas for next week", "general", True),
])
def test_the_week_ahead_is_said_only_where_a_day_to_come_is(ask, kind, week):
    """A 2B model read the seven days out as its small talk, and closed a lesson with "a note on your calendar"."""
    system = librarian.build_conversational_messages(ask, kind)[0]["content"]
    assert ("the next seven days are" in system) is week and "The current date and time is" in system


def test_with_a_model_the_tour_never_speaks_of_being_without_one():
    said = {capability.overview("what can you do", model_running=True, voice=voice, seed=str(n)) for n in range(40) for voice in ("natural", "professional")}
    assert not [text for text in said if "ithout a model" in text or "no model" in text or "On my own" in text]


@pytest.mark.parametrize("style", librarian.STYLE_HINTS)
def test_a_turn_with_no_notes_is_not_told_to_mention_them(style):
    """The lesson gained "A hidden connection to the notes": one hint asked for a link between notes, the next forbade it."""
    system = librarian.build_conversational_messages("teach me the quadratic equation", "general", style=style)[0]["content"]
    assert "link between notes" not in system and "every relevant note" not in system


READ_IT = {"content": "", "tool_calls": [{"name": "get_note", "arguments": {"note_id": RUNNING["id"]}}]}


def test_a_note_sent_whole_is_not_read_again(app_state, monkeypatch):
    """A real 2B model read the passport note it already had, then the car's, and stopped after four rounds and 149 s."""
    ran = []
    monkeypatch.setattr(agent.tools, "execute_tool", lambda _s, name, args, **_: ran.append(name) or {"id": args["note_id"], "content": "x"})
    ask = "when is my running coach due to visit"
    said, events = _turn(ask, READ_IT, "Tempo run on Tuesday.")
    assert said.offered[0] and said.offered[1] == set() and not ran, "it has the note, so the next round is the answer"
    assert "Tempo run" in "".join(e.get("delta", "") for e in events if e.get("type") == "answer")
    said, _events = _turn(ask, {"content": "", "tool_calls": [{"name": "get_note", "arguments": {"note_id": 999}}]}, "Nothing.")
    assert ran == ["get_note"], "a note it was not sent is read"


@pytest.mark.parametrize("ask, notes", [
    ("which notes link to my running coach", (RUNNING, FERN)),
    ("add a line to my running note", (RUNNING, FERN)),
    ("when is my running coach due to visit", ({**RUNNING, "kind": "document"}, FERN)),
])
def test_what_the_prompt_does_not_hold_is_read(app_state, monkeypatch, ask, notes):
    ran = []
    monkeypatch.setattr(agent.tools, "execute_tool", lambda _s, name, args, **_: ran.append(name) or {"id": 1, "content": "x", "notes": []})
    _turn(ask, READ_IT, "Tempo run on Tuesday.", "Tempo run on Tuesday.", "Tempo run on Tuesday.", notes=notes)
    assert "get_note" in ran
