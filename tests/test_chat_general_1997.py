"""Chat with a model running (INBOX 1997; L-chat-3653 to L-chat-3657): what a turn is about, what it is sent, and what
never reaches its prose. The model is a fake transport; the real one's checks are in `test_chat_model_evals.py`."""

from __future__ import annotations

import json
from types import SimpleNamespace
from pathlib import Path

import pytest

from tessellate.ai import cite_marks, general_ask, intent, librarian, presets, relevance, think_limit
from tessellate.ai.answer_trim import trim_assistant_padding
from tessellate.ai.openai_client import OpenAICompatClient
from tessellate.api import chat_general
from tessellate.search import search_manager

ROOT = Path(__file__).resolve().parent.parent
NOTES = [
    "Dentist on Tuesday at 3pm, bring the insurance card",
    "The boiler was serviced in March by Heatwise, next service due in a year",
    "TCP handshake: SYN, SYN-ACK, ACK opens a connection",
    "Ran 5k along the river, felt slow after the flu",
    "Lasagne recipe: ragu, bechamel, eight sheets, 40 minutes",
]


@pytest.mark.parametrize(
    ("question", "general"),
    [
        ("teach me the quadratic equation", True),
        ("can you explain how vaccines work?", True),
        ("what is the capital of Australia?", True),
        ("give me a haiku about rain", True),
        ("how do I cook rice", True),
        ("when is my dentist appointment", False),
        ("what did I write about running", False),
        ("tell me about my boiler", False),
        ("who is Dana", False),
        ("what happened last week", False),
        ("find the note about lasagne", False),
        ("the boiler is broken", False),
        ("show me tomatoes", False),
        ("have a look", False),
        ("do the thing", False),
        ("what's this?", False),
        ("can you delete the old ones", False),
        ("can you explain tides", True),
        ("show me how to tie a bowline", True),
    ],
)
def test_a_question_is_general_or_the_persons(question, general):
    assert general_ask.is_general(question) is general


@pytest.mark.parametrize("said", ["show me an example", "Give me an example please", "for example?", "another example", "can you show me an example?", "why?", "explain it more simply"])
def test_a_turn_with_no_subject_leans_on_the_last_question(said):
    history = [{"question": "what is recursion", "answer": "..."}, {"question": "another example", "answer": "..."}]
    assert general_ask.leans_on(said, history) == "what is recursion"
    assert general_ask.leans_on(said, []) == ""


@pytest.mark.parametrize("said", ["yes", "thanks", "ok", "what about running", "show me an example of recursion", "tell me more about my boiler"])
def test_a_turn_that_names_a_subject_or_is_social_leans_on_nothing(said):
    assert general_ask.leans_on(said, [{"question": "what is recursion"}]) == ""


KNOWN = frozenset({1, 2, 3, 6, 15})


@pytest.mark.parametrize(
    ("said", "kept"),
    [
        ("Service it in March (Note 6, 15).", "Service it in March."),
        ("Service it [Note 3].", "Service it."),
        ("Service it (see notes 1 and 2) soon.", "Service it soon."),
        ("According to note 6, the boiler is due.", "The boiler is due."),
        ("The boiler is due, according to note 6.", "The boiler is due."),
        ("Note 6 says the boiler is due.", "Your note says the boiler is due."),
        ("In notes 1, 2 and 3, the boiler is due.", "The boiler is due."),
        ("The first, and note 6 says so too.", "The first, and your note says so too."),
        ("Lecture note 6 says entropy grows.", "Lecture note 6 says entropy grows."),
        ("In lecture note 6, entropy grows.", "In lecture note 6, entropy grows."),
        ("It is in Release notes 2.", "It is in Release notes 2."),
        ("Sticky note 3: buy milk", "Sticky note 3: buy milk"),
        # not the prompt's numbers, or not a number at all
        ("Lecture note 9 says it.", "Lecture note 9 says it."),
        ("Take note 1 day before.", "Take note 1 day before."),
        ("See `note 6` in the code.", "See `note 6` in the code."),
        ("It is due in 6 days.", "It is due in 6 days."),
        ('**Note 6** says: "Service it."', 'Your note says: "Service it."'),
        ("As in **Note 6**, rent is up.", "Rent is up."),
        ("See note 6 and *notes 6 and 15*.", "See your note."),
        ("- Note 6: new shoes", "- new shoes"),
        ("### Note 6\nRent.", "### Your note\nRent."),
        ("Take note 6 minutes in.", "Take note 6 minutes in."),
        ("Let me read note 6 fully to see.", "Let me read your note fully to see."),
        ("I opened note 6 again.", "I opened your note again."),
        ("Note 6 eggs and 6 percent.", "Note 6 eggs and 6 percent."),
    ],
)
def test_a_note_number_never_reaches_the_prose(said, kept):
    assert cite_marks.without_numbers(said, KNOWN) == kept


def test_a_bracketed_number_is_never_drawn_while_it_streams():
    scrubber = cite_marks.MarkScrubber({}, KNOWN)
    drawn = ""
    for piece in ["It is due", " (No", "te 6", ", 15", ") in", " March (not", " May)."]:
        drawn += scrubber.feed(piece)
        assert "ote 6" not in drawn
    assert drawn + scrubber.flush() == "It is due in March (not May)."


# --- which notes a model is sent -----------------------------------------


class _Entry:
    def __init__(self, ident: int, content: str) -> None:
        self.id, self.content, self.tags = ident, content, ""


class _Found:
    def __init__(self, entries, connected=()) -> None:
        self.entries, self.connected_ids, self.mode, self.match_info = entries, set(connected), "hybrid", {}


def _keep(monkeypatch, question, leads, connected=()):
    entries = [_Entry(i, text) for i, text in enumerate(NOTES, start=1)]
    monkeypatch.setattr(search_manager, "meaning_leads", lambda *a: (leads, False))
    return [e.id for e in relevance.keep(None, question, _Found(entries, connected), None)]


def test_unrelated_notes_are_dropped_by_how_far_they_stand_over_the_mean(monkeypatch):
    assert _keep(monkeypatch, "teach me the quadratic equation", {i: (0.1, 0.66) for i in range(1, 6)}) == []
    assert _keep(monkeypatch, "how do computers open a link to each other", {3: (0.24, 0.6), 1: (0.1, 0.66)}) == [3]


def test_a_personal_question_keeps_the_note_that_holds_its_word(monkeypatch):
    assert _keep(monkeypatch, "when is my dentist appointment", {1: (0.02, 0.4)}) == [1]
    # nothing clears the floor: the nearest two, never all five
    assert _keep(monkeypatch, "how is my heating", {2: (0.13, 0.5), 5: (0.12, 0.5), 4: (0.11, 0.5), 1: (0.02, 0.4)}) == [2, 5]


def test_a_linked_note_goes_with_the_match_it_was_linked_to(monkeypatch):
    assert _keep(monkeypatch, "when is my dentist appointment", {}, connected=[2]) == [1, 2]
    assert _keep(monkeypatch, "teach me the quadratic equation", {}, connected=[2]) == []


# --- the whole turn, over a fake model ------------------------------------


def _stream(client, question, **body):
    with client.stream("POST", "/chat/stream", json={"question": question, **body}) as response:
        return [json.loads(line) for line in response.iter_lines() if line]


def _asked(fake) -> list[dict]:
    """The messages of the chat's own last model call, not the janitor's."""
    return next(m for m in reversed(fake.chat_calls) if "filing assistant" not in m[0]["content"].lower())


def _own_calls(fake) -> list:
    """The model calls the chat made, without the filing of the notes behind it."""
    return [m for m in fake.chat_calls if "filing assistant" not in m[0]["content"].lower()]


def _text(events):
    final = [e["text"] for e in events if e["type"] == "answer_final"]
    after = "".join(e.get("delta", "") for e in events if e["type"] == "answer")
    return final[-1] if final else after


@pytest.fixture()
def notebook(ai_client):
    for text in NOTES:
        made = ai_client.post("/entries", json={"content": text})
        assert made.status_code in (200, 201)
    return ai_client


@pytest.mark.parametrize("tools", [False, True])
def test_general_knowledge_is_taught_with_no_notes_and_one_line_says_so(notebook, fake_ollama, tools):
    events = _stream(notebook, "teach me the quadratic equation", use_tools=tools)
    sent = _asked(fake_ollama)
    prompt = "\n".join(m["content"] for m in sent)
    assert librarian.GENERAL_BRIEF in prompt
    assert not any(note[:20] in prompt for note in NOTES)
    assert _text(events).rstrip().endswith(general_ask.NOT_FROM_NOTES)
    meta = next(e for e in events if e["type"] == "meta")
    assert meta["raw_results"] == []
    kinds = {e["type"] for e in events}
    assert not kinds & {"grounding", "why", "offer", "hint"}


def test_a_question_about_the_person_still_reads_their_notes(notebook, fake_ollama):
    events = _stream(notebook, "when is my dentist appointment?", use_tools=False)
    meta = next(e for e in events if e["type"] == "meta")
    assert [r["content"][:7] for r in meta["raw_results"]] == ["Dentist"]
    assert general_ask.NOT_FROM_NOTES not in _text(events)


#: Moved 2026-12-26 (L-chat-3654, decided): these two turns were the model's, handed the app's list; a small model told of
#: notes that are not there, so the app answers both itself.
@pytest.mark.parametrize("tools", [False, True])
@pytest.mark.parametrize("used", ["", "app"])
def test_the_app_tells_what_it_can_do_and_shows_an_example_with_a_model_up(notebook, fake_ollama, tools, used):
    fake_ollama.chat_calls.clear()
    before = [{"question": "when is the boiler due", "answer": "In March.", "used": "notes"}]
    first = _text(_stream(notebook, "what can you do?", use_tools=tools, history=before))
    assert "your notes" in first and not _own_calls(fake_ollama)
    history = [{"question": "what can you do?", "answer": first, **({"used": used} if used else {})}]
    events = _stream(notebook, "show me an example", use_tools=tools, history=history)
    assert not _own_calls(fake_ollama)
    assert next(e for e in events if e["type"] == "meta")["raw_results"], _text(events)
    assert "example" not in _text(events).lower()


def test_an_example_after_a_lesson_is_the_models(notebook, fake_ollama):
    history = [{"question": "teach me the quadratic equation", "answer": "x squared.", "used": "neither"}]
    _stream(notebook, "show me an example", use_tools=False, history=history)
    assert "teach me the quadratic equation" in "\n".join(m["content"] for m in _asked(fake_ollama))


def test_an_example_with_no_model_is_an_ask_about_the_persons_own_notes(client):
    for text in [*NOTES, "The boiler man rang about the boiler", "Boiler pressure is 1.4 bar"]:
        client.post("/entries", json={"content": text})
    history = [{"question": "what can you do?", "answer": "I can search your notes."}]
    said = _text(_stream(client, "show me an example", history=history))
    assert "example" not in said.lower()
    assert "notes" in said, said


@pytest.mark.parametrize("said", ["how are you doing today?", "can you search the web?"])
def test_small_talk_and_the_apps_own_questions_run_without_thinking(notebook, fake_ollama, said):
    _stream(notebook, said, use_tools=True)
    assert fake_ollama.chat_modes and set(fake_ollama.chat_modes) == {presets.CHAT_MODE}


# --- thinking off, over the OpenAI dialect ---------------------------------


@pytest.mark.parametrize(("asked", "ran"), [("normal", presets.TEACH_MODE), (None, presets.TEACH_MODE), ("quick", "quick"), ("detailed", "detailed")])
def test_a_taught_turn_thinks_only_when_detailed_was_picked(asked, ran):
    assert chat_general.mode_for(intent.GENERAL, asked, []) == ran
    assert chat_general.mode_for(intent.NOTES, asked, []) == asked
    assert presets.resolve(presets.TEACH_MODE).think is False


class _Reply:
    def __init__(self, status: int) -> None:
        self.status_code, self.text = status, ""

    def close(self) -> None:
        pass


def test_thinking_off_is_sent_and_a_server_that_refuses_the_field_is_asked_without_it(monkeypatch):
    client = OpenAICompatClient(base_url="http://127.0.0.1:1/v1")
    assert client.request_extras(presets.CHAT_MODE) == {"chat_template_kwargs": {"enable_thinking": False}}
    assert client.request_extras("normal") == {}
    asked = []

    def send(payload, stream):
        asked.append(dict(payload))
        return _Reply(400 if "chat_template_kwargs" in payload else 200)

    monkeypatch.setattr(client, "_send", send)
    assert client._post({"model": "m", **client.request_extras(presets.CHAT_MODE)}, False).status_code == 200
    assert ["chat_template_kwargs" in p for p in asked] == [True, False]
    assert client.request_extras(presets.CHAT_MODE) == {}



# --- the greeting line and the model's name (L-chat-3657) ------------------


@pytest.mark.parametrize(
    ("said", "kept"),
    [
        ("Hello, Sam. The boiler is due in March.", "The boiler is due in March."),
        ("Hey Sam! The boiler is due in March.", "The boiler is due in March."),
        ("Hello World is the name of the note.", "Hello World is the name of the note."),
    ],
)
def test_a_greeting_goes_with_the_name_in_it(said, kept):
    assert trim_assistant_padding(said) == kept


def test_a_model_that_says_hello_back_keeps_its_hello(notebook, fake_ollama, monkeypatch):
    monkeypatch.setattr(fake_ollama, "_reply_text", lambda messages: "Hello, Sam. What is on your mind?")
    assert _text(_stream(notebook, "how are you doing today?", use_tools=False)) == "Hello, Sam. What is on your mind?"


def test_the_newest_notes_standing_in_for_a_miss_are_no_source_of_a_general_answer():
    found = SimpleNamespace(entries=[SimpleNamespace(id=1)], mode="recent", connected_ids=set())
    assert relevance.keep(None, "teach me the quadratic equation", found, None) == []
    assert relevance.keep(None, "what did I write last", found, None) == found.entries


def test_the_number_of_a_note_a_tool_read_leaves_the_prose_too(notebook, fake_ollama):
    far = notebook.post("/entries", json={"content": "Walked by the river and it helped."}).json()["id"]
    fake_ollama.librarian_reply = f"Your shoes are worn out. **Note {far}** mentions that you walked by the river."
    said = _text(_stream(notebook, "what do my notes say about running shoes", use_tools=True))
    assert "note mentions that you walked" in said and str(far) not in said


class _Thinker:
    """A provider that thinks one piece a second for `seconds`, then answers."""

    def __init__(self, seconds: int) -> None:
        self.now, self.seconds, self.modes = 0.0, seconds, []

    def chat_stream(self, _model, _messages, mode=None):
        self.modes.append(mode)
        for _ in range(self.seconds if presets.resolve(mode).think is not False else 0):
            self.now += 1
            yield {"thinking_delta": "hm "}
        yield {"content_delta": "Friday."}
        yield {"stats": {"output_tokens": 1}}


@pytest.mark.parametrize(
    ("mode", "seconds", "asked"),
    [("normal", 90, ["normal", presets.BACKGROUND_MODE]), ("normal", 10, ["normal"]), ("detailed", 90, ["detailed"])],
)
def test_normal_stops_a_long_think_and_answers(monkeypatch, mode, seconds, asked):
    thinker = _Thinker(seconds)
    monkeypatch.setattr(think_limit, "clock", [lambda: thinker.now])
    pieces = list(think_limit.enough(lambda m: thinker.chat_stream("m", [], m), mode, "m"))
    assert thinker.modes == asked
    assert [p["content_delta"] for p in pieces if "content_delta" in p] == ["Friday."]
    assert thinker.now <= max(seconds if len(asked) == 1 else 0, think_limit.THINK_SECONDS + 1)
