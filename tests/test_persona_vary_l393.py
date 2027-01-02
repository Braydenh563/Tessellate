"""The composer's own answers said another way each chat (L-chat-393).

The owner, 2026-12-07: the composer's responses "as varied as the avatar
procedural generation". Measured before: a found, nothing-found, count and
list answer, each Confirm line and the follow-on chips had one wording over
200 chats (scratchpad vary_probe). Now each shape has at least 12 over 200
chats, with no persona and with each of five, while every fact, count, quote
and link is said again word for word. A request for the bare answer ("just
the number", "one line", "no chatter") is never varied or dressed: the owner's
bar is that chat complies with every exact request. Function level over 200
chat keys, built as the service builds them (`persona_vary.for_voice`), and
through the real `/chat/stream`, no model, on a fixed clock.
"""

from __future__ import annotations

import hashlib
import json
import re

import pytest

from tessellate.ai import greeting_voice, librarian, persona_answer, persona_vary, spelling
from tessellate.ai import persona_vary_parts as parts
from tessellate.entry import manager
from tests._clock import SUITE_NOW, pin_clock

CHATS = 200
FLOOR = 12

CUSTOM = [
    {"name": "Tired Wizard", "prompt": "You are a tired old wizard who has seen it all."},
    {"name": "Snarky Overachiever", "prompt": "You are a snarky overachiever who answers with smug confidence."},
    {"name": "Overly Dramatic Narrator", "prompt": "You narrate every answer as an overly dramatic epic."},
]
_BUILTIN = {p["name"]: p["prompt"] for p in librarian.BUILTIN_PERSONAS}
#: No persona (Atlas), then five: two built in, three of the owner's own.
VOICES = {
    "none": greeting_voice.Voice(),
    "Coach": greeting_voice.voice_of(_BUILTIN["Coach"], "Coach"),
    "Analyst": greeting_voice.voice_of(_BUILTIN["Analyst"], "Analyst"),
    **{p["name"]: greeting_voice.voice_of(p["prompt"], p["name"]) for p in CUSTOM},
}

LIST_BODY = (
    "- [Banana bread](#/notes/1): Bake the banana bread at 180C for 50 minutes. · Recipes\n"
    "- [Rye bread](#/notes/3): Rye bread wants a long proof overnight. · Recipes\n"
    "- [Sourdough bread](#/notes/2): Feed the bread starter every morning. · Recipes"
)
#: Each shape as the composer says it (taken from `/chat/stream`), and what must be said again exactly.
CANON = {
    "found": ("Your notes say 50 minutes, in Banana bread: Bake the banana bread at 180C for 50 minutes.",
              ["50 minutes", "Banana bread", ": Bake the banana bread at 180C for 50 minutes."]),
    "nothing": ("I couldn't find anything on “boiler”. Is there another word you might have used?", ["“boiler”"]),
    "general": ("That's general knowledge rather than something in your notes. Turn on web search in "
                "[Settings](#/settings/websearch) to look it up.",
                ["Turn on web search in [Settings](#/settings/websearch) to look it up."]),
    "count": ("There are three notes about bread.\n\nYou wrote “Rye bread wants a long proof overnight”.",
              ["three notes", "bread", "\n\nYou wrote “Rye bread wants a long proof overnight”."]),
    #: What the notebook's own tables say since L-chat-3660: of any kind, over a list or with its names after it.
    "table": ("You have 3 notes about bread. They are [**Rye bread**](#/notes/3) and two more.",
              ["3 notes about bread", " They are [**Rye bread**](#/notes/3) and two more."]),
    "table_list": ("You have 2 open reminders about “St. Ives” due this week, soonest first:\n\n- Pay rent",
                   ["2 open reminders about “St. Ives” due this week, soonest first:\n\n- Pay rent"]),
    "list": (f"I found three notes about “bread”.\n\n{LIST_BODY}", ["three notes", "“bread”", f".\n\n{LIST_BODY}"]),
    "act": ("I will make a new note: “Garden ideas”. Confirm or Cancel.", ["make a new note: “Garden ideas”", "Confirm", "Cancel"]),
    "remind": ("I will remind you tomorrow at 9am: call mum. Confirm or Cancel.", ["remind you tomorrow at 9am: call mum", "Confirm", "Cancel"]),
}
BARE = "Rye bread wants a long proof overnight."
CHIPS = ["What else have I saved about the banana bread?", "When did I last write about the banana bread?", "Open “Banana bread”"]


def _seed(i: int) -> str:
    """A chat's seed as `chat_said._reply_seed` makes it: its first question's salt, the day, the attempt."""
    return f"{hashlib.sha1(f'chat {i}'.encode()).hexdigest()[:12]}:2026-08-01:0"


def _said(shape: str, name: str, i: int, turn: int = 1) -> str:
    key, voice = persona_vary.for_voice(_seed(i), VOICES[name])
    text, _shape = persona_vary.reword(CANON[shape][0], key=key, turn=turn, voice=voice)
    return text


@pytest.mark.parametrize("name", list(VOICES))
@pytest.mark.parametrize("shape", list(CANON))
def test_each_shape_has_twelve_wordings_over_200_chats(shape, name):
    said = {_said(shape, name, i) for i in range(CHATS)}
    assert len(said) >= FLOOR, (shape, name, len(said))


@pytest.mark.parametrize("name", list(VOICES))
@pytest.mark.parametrize("shape", list(CANON))
def test_the_facts_quotes_and_links_are_said_again_word_for_word(shape, name):
    for i in range(CHATS):
        text = _said(shape, name, i)
        for fact in CANON[shape][1]:
            #: "Three notes are about bread": a count may open the sentence.
            assert fact in text or fact[:1].upper() + fact[1:] in text, (shape, name, fact, text)
        assert text.count("#/notes/") == CANON[shape][0].count("#/notes/")


@pytest.mark.parametrize("name", list(VOICES))
@pytest.mark.parametrize("shape", list(CANON))
def test_every_wording_keeps_the_copy_rules(shape, name):
    for i in range(CHATS):
        text = _said(shape, name, i)
        assert chr(0x2014) not in text and "!" not in text, text
        assert not text[:1].islower(), text
        assert not re.search(r"\b(\w+) \1\b", text.split("\n", 1)[0].lower()), text


def test_a_bare_found_answer_still_opens_on_the_fact_and_says_where_it_is_from():
    key = lambda i: persona_vary.for_voice(_seed(i), VOICES["none"])[0]  # noqa: E731
    said = {persona_vary.reword(BARE, key=key(i), turn=1, quotes=[BARE])[0] for i in range(CHATS)}
    assert len(said) >= FLOOR
    assert all(text.startswith(BARE + " ") for text in said)
    #: A persona opens and closes it itself (`persona_answer`), so it gets no second source line.
    assert persona_vary.reword(BARE, key=key(1), turn=1, quotes=[BARE], dressed=True)[0] == BARE


@pytest.mark.parametrize("name", [n for n in VOICES if n != "none"])
def test_a_bare_found_answer_in_a_persona_is_dressed_twelve_ways(name):
    said = {persona_answer.dressed(BARE, VOICES[name], f"chat {i}", lead=True, turn=0, said=[]) for i in range(CHATS)}
    assert len(said) >= FLOOR, (name, len(said))
    assert all(BARE in text for text in said)


@pytest.mark.parametrize("name", list(VOICES))
def test_the_follow_on_chips_have_twelve_wordings_and_keep_their_subject(name):
    key = lambda i: persona_vary.for_voice(_seed(i), VOICES[name])[0]  # noqa: E731
    said = {tuple(persona_vary.offers(CHIPS, key=key(i), turn=1)) for i in range(CHATS)}
    assert len(said) >= FLOOR, len(said)
    for chips in said:
        assert all("the banana bread" in c for c in chips[:2]) and chips[2] == CHIPS[2]


def test_consecutive_turns_of_one_chat_never_say_the_lead_the_same_way():
    for shape in CANON:
        key, voice = persona_vary.for_voice(_seed(7), VOICES["none"])
        recent: list[str] = []
        for turn in range(8):
            text, _ = persona_vary.reword(CANON[shape][0], key=key, turn=turn, recent=recent[-3:], voice=voice)
            if recent:
                assert text.split("\n", 1)[0] != recent[-1].split("\n", 1)[0], (shape, turn)
            recent.append(text)


def test_every_part_is_a_word_the_speller_knows():
    tables = [parts.FOUND_TAILS, parts.FOUND_MEASURED, parts.COUNT_FRAMES, parts.TABLE_FRAMES, parts.LIST_FRAMES, parts.NONE_FRAMES,
              parts.NONE_ASKS, parts.GENERAL_FRAMES, parts.CONFIRM_HEADS, parts.CONFIRM_TAILS,
              *parts.OFFERS]
    words = {w for table in tables for line in table for w in re.findall(r"[A-Za-z']+", re.sub(r"\{\w+\}", " ", line))}
    assert words and not [w for w in words if not spelling.is_word(w.lower().strip("'"))]
    for line in (line for table in tables for line in table):
        assert chr(0x2014) not in line and "!" not in line, line


def test_only_a_count_of_what_the_notebook_keeps_is_said_another_way():
    for said in ("You have 4 weeks until the exam.", "You have no tags yet.", "You have 3 ripe bananas to use."):
        assert persona_vary.reword(said, key="k", turn=1) == (said, "")


def test_a_reworded_answer_still_counts_as_the_one_before():
    """"and kyoto?" after the budget must not give the budget again, however the budget was said."""
    for shape in ("count", "table", "table_list", "list", "found"):
        last = [{"question": "q", "answer": _said(shape, "Coach", 3)}]
        assert persona_vary.repeats(CANON[shape][0], last)
    bare = persona_vary.reword(BARE, key="k", turn=1, quotes=[BARE])[0]
    assert persona_vary.repeats(BARE, [{"question": "q", "answer": bare}])
    assert not persona_vary.repeats("Kyoto for 4 nights.", [{"question": "q", "answer": bare}])


@pytest.mark.parametrize(
    ("question", "kind"),
    [("how many notes mention bread, just the number", "count"), ("just give me the count", "count"),
     ("how many notes mention bread? jsut the cuont", "count"), ("list my bread notes, one line", "line"),
     ("what is the oven temperature, no chatter", "plain"), ("no chaterr please", "plain"),
     ("keep it short", "plain"), ("how many notes mention bread", ""), ("what is on my shopping list", "")],
)
def test_a_request_for_the_bare_answer_is_read(question, kind):
    assert persona_vary.plain_asked(question) == kind


def test_the_bare_answer_is_the_count_or_one_line_and_nothing_else():
    assert persona_vary.terse(CANON["count"][0], "count") == "There are three notes about bread."
    #: A note's own words are no count ("It needs three ripe bananas").
    assert persona_vary.terse("Here is the note: It needs three ripe bananas.", "count") == "Here is the note: It needs three ripe bananas."
    line = persona_vary.terse(CANON["list"][0], "line")
    assert "\n" not in line and line.startswith("I found three notes about “bread”.") and "[Rye bread](#/notes/3)" in line
    assert persona_vary.terse(CANON["found"][0], "plain") == CANON["found"][0]


# --- through the real chat -----------------------------------------------------------------------

NOTES = [
    "# Banana bread\n\nBake the banana bread at 180C for 50 minutes. It needs three ripe bananas.",
    "# Sourdough bread\n\nFeed the bread starter every morning.",
    "# Rye bread\n\nRye bread wants a long proof overnight.",
]


@pytest.fixture(autouse=True)
def _scratch(tmp_path, monkeypatch):
    monkeypatch.setenv("TESSELLATE_DATA_DIR", str(tmp_path))
    pin_clock(monkeypatch, SUITE_NOW)


@pytest.fixture
def notebook(client, session):
    client.put("/preferences", json={"personas": CUSTOM})
    for text in NOTES:
        manager.create_entry(session, text, category_name="Recipes")
    session.commit()

    def ask(question: str, chat: int | None, persona: str | None = None) -> dict:
        history = [] if chat is None else [{"question": f"chat question {chat}", "answer": "ok"}]
        body = {"question": question, "history": history, **({"persona": persona} if persona else {})}
        events: dict[str, list] = {}
        with client.stream("POST", "/chat/stream", json=body) as r:
            for line in r.iter_lines():
                if line.strip():
                    event = json.loads(line)
                    events.setdefault(event["type"], []).append(event)
        events["text"] = "".join(e.get("delta", "") for e in events.get("answer", []))
        return events

    return ask


def test_a_chat_says_the_count_another_way_and_the_count_never_moves(notebook):
    #: "about", not "mention": a word count is its own stats answer since d61f0b8c23.
    said = {notebook("how many notes about bread", chat)["text"] for chat in range(12)}
    assert len(said) >= 6, said
    leads = [text.split("\n", 1)[0].lower() for text in said]
    assert all("3 notes" in lead and "bread" in lead for lead in leads), leads


def test_the_first_answer_of_a_new_chat_keeps_the_composers_words(notebook, monkeypatch):
    questions = ("how many notes mention bread", "how long do I bake the banana bread", "list my notes about bread")
    first = [notebook(q, None)["text"] for q in questions]
    monkeypatch.setattr(persona_vary, "reword", lambda text, **_kw: (text, ""))
    assert first == [notebook(q, None)["text"] for q in questions]


@pytest.mark.parametrize("persona", [None, "Coach", "Tired Wizard"])
def test_just_the_number_is_the_count_alone_in_every_chat_and_persona(notebook, persona):
    #: "about", not "mention" (d61f0b8c23).
    said = {notebook("how many notes about bread, just the number", chat, persona)["text"] for chat in range(4)}
    assert said == {"You have 3 notes about bread."}


@pytest.mark.parametrize("persona", [None, "Coach", "Tired Wizard"])
def test_no_chatter_is_the_plain_answer_with_no_persona_lines(notebook, persona):
    said = {notebook("how long do I bake the banana bread, no chatter", chat, persona)["text"] for chat in range(4)}
    assert said == {"Your notes say 50 minutes, in Banana bread: Bake the banana bread at 180C for 50 minutes."}


def test_one_line_is_one_line(notebook):
    #: "about", not "mention" (d61f0b8c23).
    for chat in range(3):
        text = notebook("how many notes about bread, one line", chat, "Coach")["text"]
        assert text and "\n" not in text.strip() and re.search(r"\b3 notes\b", text), text

