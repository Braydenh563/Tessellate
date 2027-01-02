"""Source text: the no-model lines and the placeholder are fixed copy, read from the files that hold them (the last
test). The rest is behaviour: a question a note answers keeps that note, and one anyone could answer is sent none (L-chat-8400, L-chat-7738).

Measured before: 6 of 20 lost their note on `/chat/stream` and 9 on `/chat` when only words were searched ("until", "days"
and "cost" counted as what was asked about), so a model made up the date the note held; and with search by meaning the
capital of Portugal was sent a holiday in Lisbon."""

from __future__ import annotations

import re
from pathlib import Path
from types import SimpleNamespace

import pytest

from tessellate.ai import general_ask, relevance
from tessellate.core import deps
from tests.fakes import FakeEmbeddingService
from tests.test_chat_model_evals import OWN_ASKS, OWN_NOTES

#: Written after the rule and not tuned on: (question, the note that answers it, or None for anyone's).
MORE_ASKS = [
    ("when does the MOT run out", "Car"),
    ("where is the boiler man's number", "Boiler"),
    ("how much did the tyres come to", "Car"),
    ("which garage quoted for the tyres", "Car"),
    ("how wide is the door", "Sofa"),
    ("what day is rent due", "Landlord"),
    ("what strings go on the guitar", "Guitar"),
    ("who teaches the guitar lesson", "Guitar"),
    ("where is the wifi password", "Wifi"),
    ("how many days until the release", "Meeting"),
    ("when did the vet see Biscuit", "Vet"),
    ("what was the plumber's name", "Plumber"),
    ("how long is the Lisbon holiday", "Holiday"),
    ("when do the raspberries need moving", "Garden"),
    ("how many years until the passport runs out", "Passport"),
    ("which airport is the flight from", "Holiday"),
    ("what got cut from the budget", "Budget"),
    ("how many weeks are in a year", None),
    ("what is the speed of light", None),
    ("how do vaccines work", None),
    ("who wrote Hamlet", None),
    ("explain the water cycle", None),
    ("how many days does it take to orbit the moon", None),
    ("what is a mortgage", None),
    ("teach me how to factorise", None),
    ("what is the time zone of Japan", None),
    ("why is the sky blue", None),
    ("how much does an elephant weigh", None),
    ("what causes tides", None),
    ("how long does it take to learn piano", None),
]
ASKS = [(question, title) for question, title, _words in OWN_ASKS] + MORE_ASKS
BODIES = {note.split("\n")[0][2:]: note.split("\n\n")[1] for note in OWN_NOTES}
TELLING = re.compile(r"[A-Za-z]{3,}|\d+")




@pytest.fixture
def notebook(ai_client, fake_ollama):
    """Only words are searched: the stand-in vectors say nothing true of likeness."""
    deps.override_ai(embeddings=FakeEmbeddingService(available=False))
    for note in OWN_NOTES:
        saved = ai_client.post("/entries", json={"content": note})
        assert saved.status_code < 300
    return ai_client


def _ask(client, route: str, question: str) -> str:
    if route == "/chat":
        return client.post(route, json={"question": question}).text
    with client.stream("POST", route, json={"question": question, "use_tools": False}) as reply:
        return "\n".join(reply.iter_lines())


def _told(fake, client, route: str, question: str) -> str:
    """What the model was handed for the turn past the rules, or the app's own answer when it needed no model."""
    before = len(fake.chat_calls)
    answered = _ask(client, route, question)
    calls = [c for c in fake.chat_calls[before:] if "filing assistant" not in c[0]["content"].lower()]
    return " ".join(str(m["content"]) for c in calls for m in c if m["role"] != "system") if calls else answered


def _held(told: str) -> list[str]:
    """The notes with a line in `told`: a note may be cut to the line asked for, so its own words are counted."""
    said = set(TELLING.findall(told))
    found = []
    for title, body in BODIES.items():
        lines = [set(TELLING.findall(line)) for line in re.split(r"\. ", body)]
        if any(len(line & said) >= max(3, len(line) - 1) for line in lines):
            found.append(title)
    return found


@pytest.mark.parametrize("route", ["/chat/stream", "/chat"])
def test_a_note_that_answers_is_sent_and_no_other_question_gets_one(notebook, fake_ollama, monkeypatch, route):
    told = {question: _told(fake_ollama, notebook, route, question) for question, _title in ASKS}
    held = {question: _held(text) for question, text in told.items()}
    #: A countdown may be handed over as the fact the app worked out of the note, which is the answer itself.
    worked = {q for q, text in told.items() if "from today" in text or "days ago" in text}
    assert {q: held[q] for q, title in ASKS if title and title not in held[q] and q not in worked} == {}
    assert {q: held[q] for q, title in ASKS if title is None and held[q]} == {}


def test_what_a_question_measures_by_is_not_its_subject():
    assert general_ask.subjects("how many days until the dentist") == [{"dentist"}]
    assert general_ask.subjects("how much did the plumber cost") == [{"plumber"}]
    assert general_ask.subjects("how many days in a week"), "with nothing else named, the measure is the subject"


@pytest.mark.parametrize(("question", "general"), [
    ("who wrote Hamlet?", True), ("who wrote The Hobbit", True), ("who saved the most goals", True), ("which author wrote Dune", True),
    ("what did I write about Hamlet", False), ("who wrote the meeting note", False), ("what have I saved on Hamlet", False),
    ("what was saved yesterday", False), ("who wrote in my journal", False),
])
def test_who_wrote_it_asks_about_the_world_unless_it_names_the_notebook(question, general):
    assert general_ask.is_general(question) is general


@pytest.mark.parametrize(("question", "note", "over", "sent"), [
    ("what is the capital of Portugal", "Lisbon, 4 to 11 May", 0.217, False),
    ("explain photosynthesis", "Balance the equation for burning methane", 0.197, False),
    ("who wrote Hamlet", "Finished the second Le Guin", 0.166, False),
    ("how do plants feed themselves", "Photosynthesis turns light into sugar", 0.30, True),
    ("what time does the plane leave", "Lisbon, flight at 06:40", 0.187, True),
    ("what did I decide about the kitchen", "Going with the oak worktop", 0.17, True),
])
def test_likeness_alone_is_not_enough_for_a_question_anyone_could_answer(question, note, over, sent):
    """The scores are the ones the bundled model gave (2026-12-26)."""
    entry = SimpleNamespace(id=1, content=note, tags="", title="", kind=None)
    kept = relevance._bearing(question, [entry], not relevance.is_open(question), {1: (over, 0.6)}, False)
    assert bool(kept) is sent


def test_a_day_said_with_no_month_is_no_miss(ai_client, fake_ollama):
    """"Rent is 1150 pounds on the 1st" was answered "Nothing in your rent notes has a day ahead", and a model was told so."""
    fake_ollama.running = False
    ai_client.post("/entries", json={"content": "# Landlord\n\nMrs Okafor. Rent is 1150 pounds on the 1st."})
    said = _ask(ai_client, "/chat/stream", "what day is rent due")
    assert "on the 1st" in said and "has a day ahead" not in said, said[-600:]


@pytest.mark.parametrize(("question", "title", "past"), [
    ("tell me about the harbor launch", "Harbor launch plan", False),
    ("Tell me more about the kitchen renovation", "Kitchen renovation", False),
    ("tell me about the French Revolution", "Paris trip", True),
    ("teach me about the harbor launch", "Harbor launch plan", True),
    ("tell me about volcanoes", "Volcanoes poster for school", True),
])
def test_a_note_that_bears_the_name_is_what_the_thing_is(question, title, past):
    """An invented answer about the person's own launch was kept, under "general knowledge from the model"."""
    from tessellate.ai import relevance

    assert relevance.goes_past(question, [{"content": f"# {title}\n\nOn the 14th."}]) is past


@pytest.mark.parametrize(("question", "note"), [
    ("when was the boiler last looked at", "Boiler serviced in March."),
    ("when was the roof last checked", "Roof tiles replaced after the storm."),
])
def test_when_a_thing_was_last_seen_to_is_about_the_thing(question, note):
    """"Last" and "looked" were counted as what it is about, so the one note on the boiler was not sent."""
    from tessellate.ai import relevance

    held = {relevance.meaning.stem(w) for w in relevance.meaning.words_of(note)}
    assert relevance._said(question, held, False)


@pytest.mark.parametrize(("question", "general"), [
    ("whose birthday is next", False), ("who has the next birthday", False), ("whose turn is it", False),
    ("whose theory is relativity", True), ("what is the next prime after 7", True),
])
def test_whose_thing_comes_next_is_in_the_notes(question, general):
    """Read as general, the one note that holds the birthday was never put before the agent."""
    assert general_ask.is_general(question) is general


@pytest.mark.parametrize(("question", "general"), [
    ("what do I know about zanzibar", False), ("so, what do I know about zanzibar?", False), ("what do we remember about the trip", False), ("what do I currently know about tides", False),
    ("what do we know about dark matter", True), ("what do we know so far about exoplanets", True),
    ("what do I say to a friend about grief", True), ("what do I need to know about mortgages", True), ("what should I know about Zanzibar", True),
])
def test_what_one_knows_already_is_only_in_the_notes(question, general):
    """Read as advice, a miss on "what do I know about zanzibar" was answered from the model's own knowledge."""
    assert general_ask.is_general(question) is general


@pytest.mark.parametrize("asked", ["what's the internet password", "who is coming for Christmas", "what time is Easter lunch at Sam's", "where is the Christmas box", "what did the Tesla service cost"])
def test_a_thing_at_home_is_theirs_whatever_it_is_named_for(asked):
    assert not general_ask.is_general(asked)


@pytest.mark.parametrize("asked", ["why do we celebrate Christmas", "who invented the internet", "what is a password", "what is at the Earth's core"])
def test_the_world_stays_the_worlds(asked):
    assert general_ask.is_general(asked)


def test_the_copy_of_chat_and_ask_says_they_answer_more_than_the_notes():
    """The boxes said only the notes could be asked, long after both answered from the app's help and, with a model, anything (L-chat-7911)."""
    front = Path(__file__).parents[1] / "frontend"
    chat = (front / "surfaces" / "chat.html").read_text(encoding="utf-8")
    said = {name: (front / "js" / f"{name}.js").read_text(encoding="utf-8") for name in ("status-bar", "ask-compose", "chat", "tour-sections")}
    assert re.search(r'id="chat-input"[^>]*placeholder="Ask anything', chat)
    for surface in ("Ask", "Chat"):
        line = re.search(rf'"(No model needed: {surface} answers [^"]+)"', said["status-bar"])
        assert line and "your notes and help" in line[1] and "ask anything" in line[1], line
    for gone in ("answers from your notes alone", "use your notes only", "the answers come from your saved notes"):
        assert not [name for name, js in said.items() if gone in js], gone
