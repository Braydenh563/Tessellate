"""Source text: a call that forgets its mode looks like any other when it runs, so the one test that reads the code lists the calls.

What every chat turn does right (owner, 2026-12-26: L-chat-3654, 3655, 3656, the rows a second reading reopened).

A number that is no citation stays in the prose, a question about the person's own notes keeps its note, a model that thinks
too long is told once, and the app's own short jobs never think. Each test fails with its part of the wiring taken out."""

from __future__ import annotations

import ast
from pathlib import Path
from types import SimpleNamespace

import pytest

from tessellate.ai import agent_turn, cite_marks, general_ask, librarian, presets, relevance, think_limit
from tessellate.ai.answer_trim import trim_assistant_padding
from tessellate.api import chat_said
from tessellate.search import search_manager
from tests.test_chat_general_1997 import _own_calls, _stream, _text

SRC = Path(__file__).resolve().parent.parent / "src" / "tessellate"


# --- a note's number in the prose (3655, part 3) ---------------------------

NOTED = frozenset(range(1, 42))


@pytest.mark.parametrize(
    "said",
    [
        "Play notes 1, 2 and 3 of the scale.",
        "Bank notes 2 and 3 are forged.",
        "From note 1 to note 3 you go up.",
        "Based on notes 1 and 2 months of data.",
        "Play note 3 and hold it.",
        "Your lecture note 5 is short.",
        "Sticky note 3 is red.",
        "I read notes 3 days ago.",
    ],
)
def test_a_number_that_is_no_citation_stays(said):
    assert cite_marks.without_note_numbers(said, NOTED) == said


@pytest.mark.parametrize(
    ("said", "shown"),
    [
        ("Let me read note 9 fully", "Let me read your note fully"),
        ("The boiler (Note 6, 15) is fine.", "The boiler is fine."),
        ("According to note 6 the boiler is fine.", "The boiler is fine."),
        ("It was serviced, as in notes 6 and 15.", "It was serviced."),
        ("Your note 6 mentions it.", "Your note mentions it."),
        ("Note 6 says the boiler is fine.", "Your note says the boiler is fine."),
    ],
)
def test_a_citation_loses_its_number(said, shown):
    assert cite_marks.without_note_numbers(said, NOTED) == shown


def test_a_number_the_turn_was_not_given_stays():
    assert cite_marks.without_note_numbers("Note 77 says the boiler is fine.", NOTED) == "Note 77 says the boiler is fine."


def test_hello_world_is_no_greeting():
    assert trim_assistant_padding("Hello World. Done") == "Hello World. Done"


def test_a_note_a_tool_read_is_known_while_the_answer_streams(ai_client, fake_ollama):
    """A bracketed citation is held back while it streams, a tool's note as much as the prompt's own."""
    ai_client.post("/entries", json={"content": NOTES[10]})
    far = ai_client.post("/entries", json={"content": "Walked by the river and it helped."}).json()["id"]
    fake_ollama.calls(("get_note", {"id": far}))
    fake_ollama.librarian_reply = f"You walked by the river (Note {far}). The other one (Note 900) is not here, and that is all."
    events = _stream(ai_client, "when is the rent due", use_tools=True)
    assert far not in [n["id"] for n in next(e for e in events if e["type"] == "meta")["raw_results"]], "the prompt had it already"
    pieces = "".join(e["delta"] for e in events if e["type"] == "answer")
    assert "by the river. The other one (Note 900)" in pieces, [e["type"] for e in events]


# --- the person's own notes (3655, part 2) ---------------------------------

NOTES = [
    "Tomatoes: the plants on the balcony have blight, sprayed copper on Sunday.",
    "Basil is wilting by the window, moved it to shade.",
    "Plants: water the ferns every three days, the cactus monthly.",
    "Dentist appointment Thursday 2:30pm with Dr Okafor.",
    "Car: MOT runs out 14 March, tyres are fine.",
    "Gym split: Monday squat, Wednesday bench, Friday deadlift day.",
    "Boiler last looked at in October by Plumber Pete, £85.",
    "Wifi password for the internet is bluefish42.",
    "Spare key is kept under the third flowerpot.",
    "Repairs: the bike goes to Kemp Street Cycles.",
    "Rent is £950, due on the 1st.",
    "Recipe: dal with red lentils, cumin and garlic.",
    "Tuesday brain dump: call mum, buy stamps.",
]
OWN = [
    ("how are the tomatoes doing", 0), ("how's the basil", 1), ("how often should the plants be watered", 2),
    ("what time is the dentist appointment", 3), ("when does the MOT run out", 4), ("when is deadlift day", 5),
    ("when was the boiler last looked at", 6), ("whats the password for the internet", 7), ("where do I keep the spare key", 8),
    ("what is the wifi password", 7), ("when is the rent due", 10), ("how much is rent", 10), ("who is the dentist", 3),
    ("is the boiler ok", 6), ("what goes in the dal", 11), ("how often do the ferns need water", 2), ("what day is squat", 5),
    ("who fixes the bike", 9), ("are the tyres fine", 4), ("did the plumber come", 6), ("where are the stamps", 12),
    ("how do I cook the dal", 11), ("rent", 10),
]


@pytest.mark.parametrize("leads", [None, {}], ids=["no meaning search", "nothing leads"])
def test_a_question_about_the_persons_own_notes_keeps_its_note(monkeypatch, leads):
    monkeypatch.setattr(search_manager, "meaning_leads", lambda *_: (leads, False))
    monkeypatch.setattr(relevance, "manager_text", SimpleNamespace(readable_content=lambda e: e.content))
    entries = [SimpleNamespace(id=n, content=text, tags="", title=None, category="", meta=None) for n, text in enumerate(NOTES)]
    found = lambda: SimpleNamespace(entries=list(entries), mode="keyword", connected_ids=set())  # noqa: E731
    assert [q for q, note in OWN if note not in [e.id for e in relevance.keep(None, q, found(), None)]] == []


@pytest.mark.parametrize(
    ("asked", "general"),
    [
        ("where do I keep the spare key", False), ("where do I park", False), ("where do I take it", False),
        ("how do I store basil", True), ("where do I renew a passport", True), ("teach me the quadratic equation", True),
    ],
)
def test_a_persons_own_place_is_no_general_question(asked, general):
    assert general_ask.is_general(asked) is general


def test_a_turn_scores_the_notebook_once(ai_client, fake_ollama, monkeypatch, fake_embeddings):
    for text in NOTES:
        ai_client.post("/entries", json={"content": text})
    asked: list[str] = []
    real = search_manager._meaning_scores
    monkeypatch.setattr(search_manager, "_meaning_scores", lambda session, query, emb: asked.append(query) or real(session, query, emb))
    _stream(ai_client, "how are the tomatoes doing", use_tools=False)
    assert asked and len(asked) == len(set(asked))


# --- thinking (3656) -------------------------------------------------------


class _Slow:
    """The fake provider's streams, thinking a piece a second for `seconds` first; `heeds` is whether it stops when told to."""

    def __init__(self, fake, monkeypatch, seconds: int, heeds: bool = True) -> None:
        self.now, self.seconds, self.heeds, self.modes = 0.0, seconds, heeds, []
        monkeypatch.setattr(think_limit, "clock", [lambda: self.now])
        monkeypatch.setattr(think_limit, "_deaf", set())
        for name in ("chat_stream", "chat_tools_stream"):
            monkeypatch.setattr(fake, name, self._thinks_first(getattr(fake, name)))

    def _thinks_first(self, stream):
        def slow(*args, **kwargs):
            mode = kwargs.get("mode", args[-1] if isinstance(args[-1], str) else None)
            self.modes.append(mode)
            for _ in range(self.seconds if not self.heeds or presets.resolve(mode).think is not False else 0):
                self.now += 1
                yield {"thinking_delta": "hm "}
            yield from stream(*args, **kwargs)

        return slow


@pytest.mark.parametrize("tools", [False, True], ids=["plain", "agent"])
def test_a_turn_that_thinks_too_long_is_told_not_to(ai_client, fake_ollama, monkeypatch, tools):
    """Red with `think_limit.enough` taken out of api/chat_carry.py (plain) or ai/agent.py (agent)."""
    ai_client.post("/entries", json={"content": NOTES[6]})
    slow = _Slow(fake_ollama, monkeypatch, 90)
    events = _stream(ai_client, "what do my notes say about the boiler", use_tools=tools)
    assert slow.modes[1:2] == [presets.BACKGROUND_MODE] and slow.now <= think_limit.THINK_SECONDS + 1
    assert _text(events)


def test_the_model_saying_the_apps_answer_and_the_last_round_are_bounded_too(monkeypatch):
    """Red with either call given the provider's own stream (review of 2026-12-26)."""
    said = lambda *_a, **_k: iter([{"content_delta": "Friday."}])  # noqa: E731
    fake = SimpleNamespace(chat_stream=said, chat_tools_stream=said)
    slow = _Slow(fake, monkeypatch, 90)
    req = SimpleNamespace(ollama=fake, model_manager=SimpleNamespace(chat_model=lambda: "m"), mode="normal")
    assert chat_said._held_reply(req, [])["prose"] == "Friday."
    assert slow.modes == ["normal", presets.BACKGROUND_MODE]
    slow.modes.clear()
    state, card = agent_turn._TurnState(messages=[], offered=[]), SimpleNamespace(drawn=False)
    list(agent_turn._wrap_up_round(fake, "m", "normal", state, card, False))
    assert slow.modes == ["normal", presets.BACKGROUND_MODE]


def test_a_blocking_answer_that_was_only_thought_says_so():
    fake = SimpleNamespace(chat_stream=lambda *_: iter([]))
    text, thinking = librarian._written(fake, "m", [], "normal", with_notes=True)
    assert text == librarian.failed_message(True) and thinking is None


@pytest.mark.parametrize(("asked", "sent"), [
    ("how do volcanoes work, from general knowledge", "how do volcanoes work"),
    ("did you get that from general knowledge?", ""), ("is this from general knowledge", ""),
    ("what did I learn from general knowledge", ""),
])
def test_only_a_question_is_sent_on(asked, sent):
    assert general_ask.sent_on(asked) == sent


def test_a_model_that_thinks_whatever_it_is_told_is_asked_once(monkeypatch):
    fake = SimpleNamespace(chat_stream=lambda *_: iter([{"content_delta": "Friday."}]), chat_tools_stream=lambda *_: iter([]))
    slow = _Slow(fake, monkeypatch, 500, heeds=False)
    ask = lambda mode: fake.chat_stream("m", [], mode)  # noqa: E731
    assert not [p for p in think_limit.enough(ask, "normal", "m") if "content_delta" in p]
    assert slow.modes == ["normal", presets.BACKGROUND_MODE] and slow.now <= think_limit.WHOLE_SECONDS + 2
    slow.modes.clear()
    slow.now = 0.0
    list(think_limit.enough(ask, "normal", "m"))
    assert slow.modes == ["normal"] and slow.now <= think_limit.WHOLE_SECONDS + 1


def test_a_model_that_only_thinks_leaves_the_composed_answer(ai_client, fake_ollama, monkeypatch):
    ai_client.post("/entries", json={"content": NOTES[6]})
    _Slow(fake_ollama, monkeypatch, 500, heeds=False)
    assert "Pete" in _text(_stream(ai_client, "who looked at the boiler", use_tools=False))


#: Whose one-shot call may think: the person asked for reasoning about their code, or is comparing two models as they are.
THINKS = {"ai/code_assist.py": 1, "api/routes_blind.py": 1}


def test_the_apps_own_one_shot_calls_say_how_much_to_think():
    """A call with no mode thinks to the cap, and nobody reads what a one-shot call thought: five such calls took 141 to
    194 s each on a 2B model (2026-12-26)."""
    bare: dict[str, int] = {}
    for path in SRC.rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "chat" and len(node.args) == 2:
                if not any(k.arg == "mode" for k in node.keywords):
                    name = path.relative_to(SRC).as_posix()
                    bare[name] = bare.get(name, 0) + 1
    assert bare == THINKS


# --- the app says what it can do (3654) ------------------------------------


@pytest.mark.parametrize("asked", ["what can you do?", "what can you do for me", "what else can you do"])
def test_the_app_says_what_it_can_do_wherever_it_is_asked(ai_client, fake_ollama, asked):
    first = {"question": "what can you do", "answer": "I'm Atlas.", "used": "app"}
    for history in ([], [first]):
        fake_ollama.chat_calls.clear()
        events = _stream(ai_client, asked, history=history, use_tools=True)
        assert "**" in _text(events) and not _own_calls(fake_ollama) and not fake_ollama.tool_rounds, (asked, history)
