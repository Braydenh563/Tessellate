"""Source text: the offers are sentences in the phrase banks, read to see that each one has a reader.

A yes in any words to anything Atlas offered does it (L-chat-8501): one reader of yes, no, "not that one" and
"yes but ..." (`yes_no.reply`), one reader of what was offered (`composer_offers`), and a case per offer the app makes."""

from __future__ import annotations

import ast
import re
from datetime import datetime
from pathlib import Path

import pytest
from sqlalchemy import select

from tessellate.ai import composer_offers, yes_no
from tessellate.core.database import Entry
from tests import _seed_r9_1109 as r9

NOW = datetime(2026, 12, 26, 10, 0)
AI = Path(__file__).resolve().parents[1] / "src" / "tessellate" / "ai"

YES = ["yeah sure", "ok", "go on", "do it", "please", "please do", "yes please", "why not", "that would be great", "alright then", "sure thing", "yesss", "k",
       "go on then", "perfect", "let's do it", "I'd like that", "yes do that please", "sounds good to me", "👍", "by all means", "yes, go ahead", "that'd be good thanks"]
NO = ["no", "nah", "not now", "no need", "not that one", "maybe later", "I'd rather not", "no thanks", "leave it", "not really", "don't bother", "skip it", "I'm good thanks"]
NEITHER = ["ok so what is a tag", "yesterday was long", "sure the van is booked?", "note the time", "no milk today", "good morning", "thanks", "cool", "go to settings", "never eat yellow snow"]


@pytest.mark.parametrize("said", YES)
def test_every_yes_is_a_yes(said):
    assert yes_no.reply(said) == ("yes", "")


@pytest.mark.parametrize("said", NO)
def test_every_no_is_a_no(said):
    assert yes_no.says(said) == "no"


@pytest.mark.parametrize("said", NEITHER)
def test_other_words_are_neither(said):
    assert yes_no.says(said) is None


@pytest.mark.parametrize(("said", "want"), [
    ("yes but call it Pottery night", ("yes", "call it Pottery night")),
    ("Sure, tag it craft", ("yes", "tag it craft")),
    ("ok but on Friday", ("yes", "on Friday")),
    ("yeah the web", ("yes", "the web")),
    ("no, the dates", ("no", "the dates")),
    ("nah just open it", ("no", "open it")),
    ("yes", ("yes", "")),
    ("what is a tag", (None, "what is a tag")),
])
def test_a_yes_with_more_to_it_keeps_the_rest(said, want):
    assert yes_no.reply(said) == want


def _turn(answer: str, question: str = "q", **extra) -> list[dict]:
    return [{"question": question, "answer": answer, **extra}]


DAY = "Went to the pottery class and it was lovely."

#: (the kind, an answer that ends with it, the message before, what a yes says)
OFFERS = [
    ("remind", "The plumber is due.\n\nShall I remind you to call the plumber?", "q", "remind me to call the plumber"),
    ("open", "The last thing you wrote was “Kiln times”. Shall I open it?", "hello", "open the Kiln times note"),
    ("open", "Want me to open [Kiln times](#/notes/4), or pull out its dates?", "hello", "open the Kiln times note"),
    ("summary", "Want a summary of “Kiln times”?", "hello", "summarise the Kiln times note"),
    ("summary", "Should you wish, I can summarise “Kiln times”.", "hello", "summarise the Kiln times note"),
    ("summary", "Want the highlights of “Kiln times”, your newest page?", "hello", "summarise the Kiln times note"),
    ("left", "Shall I pull out what is open in “Kiln times”?", "hello", "what is left to do in the Kiln times note?"),
    ("dates", "Fancy a closer look? I can retrieve the dates or the open items in “Kiln times”.", "hello", "what dates are in the Kiln times note?"),
    ("person", "I am sorry you miss Priya. I can bring up your notes on them whenever you like.", "I miss Priya", "what do my notes say about Priya?"),
    ("person", "That is a real feeling, and a kind one. Shall I show what your notes say about Priya?", "I miss Priya", "what do my notes say about Priya?"),
    ("search", "I did not catch what “kiln glaze thing” was after. Should I look in your notes?", "kiln glaze thing", "search my notes for kiln glaze thing"),
    ("search", "Not sure what you mean by “kiln glaze thing”. Do you want your notes on it, or the web?", "kiln glaze thing", "search my notes for kiln glaze thing"),
    ("latest", "Fair enough. Want me to list your latest notes?", "dunno", "list my latest notes"),
    ("today", "Good to hear. Shall I pull up today's reminders?", "I feel great", "what's on today?"),
    ("today", "Morning. Want a look at what's on today?", "morning", "what's on today?"),
    ("tour", "Want to see what I can do with your notes?", "you're useless", "what can you do?"),
    ("joke", "Want me to search your notes for a joke?", "joke", "search my notes for a joke"),
    ("next", "Some days are like that. Want me to pull out just one thing from your notes to start with?", "I'm stressed", "what should I do next?"),
    ("pickup", "Want to pick up “Kiln times” where you left it?", "hello", "open the Kiln times note"),
    ("subject", "Two notes.\n\nWant the latest on “kiln” next?", "kiln", "what is the latest on kiln?"),
    ("subject", "Two notes.\n\nWant to know when you last wrote about “kiln”?", "kiln", "when did I last write about kiln?"),
    ("subject", "Two notes.\n\nSay “tell me more” for more on “kiln”.", "kiln", "tell me more about kiln"),
    ("say", "Yes. “Kiln times” is in the bin. Say “restore the Kiln times note” to bring it back.", "where is it", "restore the Kiln times note"),
    ("say", "Twelve cards from two notes.\n\nSay “save them” to keep the deck in your Library, or save them as a note.", "make cards", "save them"),
    ("study", "Pick one.\n\nSay yes to start a mixed quiz from these notes.", "quiz me", "quiz me on a mix of my notes"),
    ("web", "Web search is off, so I only read what is on this computer.\n\nTurn on web search", "turn on web search", "turn on web search"),
    ("web", "That's general knowledge rather than something in your notes. Turn on web search in [Settings](#/settings/websearch) to look it up.", "capital of Peru", "turn on web search"),
]


@pytest.mark.parametrize(("kind", "answer", "before", "want"), OFFERS)
def test_a_yes_to_each_offer_says_the_thing_offered(kind, answer, before, want):
    for said in ("yeah sure", "go on", "do it", "ok"):
        taken = composer_offers.read(said, _turn(answer, before), NOW)
        assert taken is not None and taken.said == want, (kind, said, taken)


@pytest.mark.parametrize("answer", [
    "That sounds like a good day. Want it kept as a note?",
    "Good for you. Shall I save a note about it?", "Well done. Would you like to record a note about it?", "Lovely. Want to note it down while the mood is good?",
    "Thanks for telling me. Shall I save it as a note?",
])
def test_a_yes_to_keeping_what_was_said_makes_that_note(answer):
    for said in ("yeah sure", "save it", "ok save it as a note", "keep it please", "yes do"):
        taken = composer_offers.read(said, _turn(answer, DAY), NOW)
        assert taken.act == {"intent": "new_note", "content": DAY}, (said, taken)


@pytest.mark.parametrize(("said", "act"), [
    ("yes but call it Pottery", {"content": f"# Pottery\n\n{DAY}"}),
    ("sure, tag it craft and clay", {"content": DAY, "tags": ["craft", "clay"]}),
    ("yes and put it in Hobbies", {"content": DAY, "in": "Hobbies"}),
    ("ok but add that I made a bowl", {"content": f"{DAY}\n\nI made a bowl"}),
    ("yes, call it Pottery and tag it craft", {"content": f"# Pottery\n\n{DAY}", "tags": ["craft"]}),
])
def test_yes_but_changes_the_note_first(said, act):
    taken = composer_offers.read(said, _turn("Thanks for telling me. Save it as a note?", DAY), NOW)
    assert taken.act == {"intent": "new_note", **act}


@pytest.mark.parametrize(("said", "answer", "want"), [
    ("yes, the dates", "Want me to open “Kiln times”, or pull out its dates?", "what dates are in the Kiln times note?"),
    ("the second", "Want me to open “Kiln times”, or pull out its dates?", "what dates are in the Kiln times note?"),
    ("no, just the dates", "Want me to open “Kiln times”, or pull out its dates?", "what dates are in the Kiln times note?"),
    ("the web please", "Not sure what you mean by “kiln”. Do you want your notes on it, or the web?", "search the web for kiln"),
    ("yes but on Monday at 5pm", "Due soon.\n\nShall I remind you to call the plumber by Friday?", "remind me to call the plumber on Monday at 5pm"),
    ("no, tomorrow at 9", "Due soon.\n\nShall I remind you to call the plumber?", "remind me to call the plumber tomorrow at 9"),
])
def test_naming_the_choice_or_the_change_takes_that_one(said, answer, want):
    assert composer_offers.read(said, _turn(answer, "kiln"), NOW).said == want


@pytest.mark.parametrize(("answer", "line"), [
    ("Thanks for telling me. Save it as a note?", "Not saved."),
    ("Due soon.\n\nShall I remind you to call the plumber?", "No reminder set."),
    ("Shall I open “Kiln times”?", "Left as it is."),
])
def test_a_no_says_what_was_not_done(answer, line):
    for said in ("no", "nah", "no thanks"):
        assert composer_offers.read(said, _turn(answer, DAY), NOW).line == line


def test_not_that_one_asks_which():
    assert composer_offers.read("not that one", _turn("Shall I open “Kiln times”?"), NOW).line == "Which note, then?"


@pytest.mark.parametrize(("said", "answer"), [
    ("yes", "You have Christmas Day off."), ("yes", "To set a reminder, say “remind me to call Sam on Friday at 9”."), ("ok", "Dentist is on 8 January at 2pm."),
    ("yes", "What would you like to look up?"), ("what is a tag", "Save it as a note?"), ("yesterday I ran", "Save it as a note?"),
    ("yes", "Your note says “Shall I open the window?”."),
])
def test_nothing_offered_or_no_yes_takes_nothing(said, answer):
    assert composer_offers.read(said, _turn(answer, DAY), NOW) is None


# --- every offer in the phrase banks is read --------------------------------------

#: An offer the app makes: a question that begins like one. "What should I look for?" asks for words, not for a yes.
_OFFERS = re.compile(r"^(?:want me to|shall i|should i|would you like me to|want a |want the |want it |save it as|do you want your notes|would you like (?:your notes|a list|to record))", re.I)
#: Asks that a yes cannot settle: they ask for a word ("anything"), or are one half of a line another reader owns.
_OPEN_ENDED = re.compile(r"\b(?:anything|something|else|once more)\b|\bnudge\b|\bshould i do\b|^shall i remind you$", re.I)


def _banked() -> list[str]:
    found = []
    for path in sorted(AI.glob("composer*.py")) + [AI / "follow_dates.py"]:
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if not (isinstance(node, ast.Constant) and isinstance(node.value, str)) or "(?" in node.value or "\\" in node.value:
                continue
            for line in re.split(r"(?<=[.?!])\s+|\||\n", node.value):
                if _OFFERS.match(line) and line.endswith("?") and not _OPEN_ENDED.search(line):
                    found.append(line)
    return sorted(set(found))


def test_the_banks_hold_offers():
    assert len(_banked()) > 25


@pytest.mark.parametrize("line", _banked())
def test_every_offer_written_in_the_app_is_taken_by_a_yes(line):
    said = re.sub(r"\{(?:t|title|subject)\}", "Kiln times", line).replace("{who}", "Priya").replace("{day}", "Friday").replace("{action}", "call the plumber")
    lead = "Two to pack, from “Kiln times”.\n\n- [ ] Gloves\n- [ ] Apron\n\n" if "checklist" in line else "Your newest note is “Kiln times”. "
    answer = f"{lead}{said}"
    assert composer_offers.read("yeah sure", _turn(answer, DAY), NOW), line


# --- in the app -------------------------------------------------------------------

@pytest.fixture
def ask(client, monkeypatch):
    r9.fix_clock(monkeypatch)

    def go(question, history=None):
        out = r9.ask(client, question, history=history)
        return out["text"], out["events"]

    return go


def _notes(session) -> list[str]:
    session.expire_all()
    return [e.content or "" for e in session.scalars(select(Entry).where(Entry.deleted_at.is_(None))).all()]


SAID = "Went to the pottery class today and it was lovely, I felt really proud of the bowl I made."


@pytest.mark.parametrize("yes", ["yeah sure", "ok", "go on", "do it", "please", "save it as a note"])
def test_the_picture_a_yes_saves_the_note_says_so_and_can_be_undone(ask, session, yes):
    text, events = ask(SAID)
    assert text.rstrip().endswith("note?"), text
    chips = [a for e in events if e.get("type") == "offer" for a in e["offer"].get("asks") or []]
    assert chips == ["Save it as a note"], "the press under the offer is the offer, not a question that fits nothing"
    reply, events = ask(yes, _turn(text, SAID))
    done = next(e for e in events if e.get("type") == "act")
    assert _notes(session) == [SAID] and done["done"] and done["undo"], (reply, events)
    assert "Went to the pottery class" in reply


def test_yes_but_call_it_saves_it_under_that_name(ask, session):
    text, _ = ask(SAID)
    ask("yes but call it Pottery", _turn(text, SAID))
    assert _notes(session) == [f"# Pottery\n\n{SAID}"]


def test_a_no_saves_nothing_and_says_so(ask, session):
    text, _ = ask(SAID)
    reply, events = ask("nah", _turn(text, SAID))
    assert reply == "Not saved." and _notes(session) == [] and not [e for e in events if e.get("type") == "offer"]
