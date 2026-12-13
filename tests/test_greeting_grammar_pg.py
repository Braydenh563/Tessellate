"""The dashboard greeting and the line under it read as English (the owner, 2026-12-13).

Seen: "Nice to see you, traveller, Brayden." (a persona's address and the name
stacked) and "You have written one note today, “Test table note”. · Pattern: ..."
(a comma before the title, a full stop run into the separator). Every persona
voice and every time of day is rendered with a name and without, the line under
it with titled and untitled notes, one and many, and the patterns below must
never appear. Model on and off pass through the same `_one_address` (decision 75).
"""

from __future__ import annotations

import re
from datetime import date, datetime, timedelta

import pytest

from tessellate.ai import address, composer_voice, persona_build
from tessellate.ai import greeting_compose as gc
from tessellate.ai import greeting_voice as gv
from tessellate.ai import greeting_voice_tables as tables
from tessellate.ai import persona_voices as pv
from tessellate.ai.persona_frames import TIMES
from tessellate.api import routes_insights
from tests._app_js import with_pieces

NAME = "Brayden"
TODAY = date(2026, 12, 13)
FACTS = gc.NotebookFacts(total=30, today=1, this_week=9, days_since_last=0, streak=4)
#: Doubled or clashing marks: ",." ".." ", ," ". ." ".,", a mark after a space, ". ·".
BAD = re.compile(r",\s*[.,;]|\.\s*\.|[.?]\s*,|\s[,.?]|\.\s*·")
#: A comma before a note's name used as the object of a count ("one note today, **X**").
COMMA_TITLE = re.compile(r"\b(?:note|notes|today|yesterday), (?:\*\*|“)")


def _banner(phrase: str, mark: str, append: bool, name: str) -> str:
    """What `withDisplayName` (dashboard.js) paints."""
    return f"{phrase}, {name}{mark}" if append and name else f"{phrase}{mark}"


def _lines(voice: str, slot: str) -> tuple[str, ...]:
    if voice == "atlas":
        return gc.PHRASES[slot]
    return (*tables.SLOTS[voice][slot], *tables.ANY.get(voice, ()), *persona_build.greetings((voice,), slot))


@pytest.mark.parametrize("voice", ["atlas", *pv.NAMES])
def test_every_persona_greeting_calls_you_one_way_at_most(voice):
    for slot in TIMES:
        for line in _lines(voice, slot):
            phrase, mark = (line[:-1], "?") if line.endswith("?") else (line, ".")
            for name in (NAME, ""):
                for append in (True, False):
                    said, add = address.one_address(phrase, name, append)
                    out = _banner(said, mark, add, name)
                    assert not BAD.search(out), out
                    assert not (name and name in out and address.addressed(out.replace(f", {name}", ""))), out
                    #: A named greeting says the name; the persona's own word is for the rest.
                    assert add or not (name and append), out


@pytest.mark.parametrize("voice", [n for n in pv.NAMES if pv._record(n).get("a")])
def test_every_address_word_a_persona_builds_is_seen(voice):
    """A line built with the persona's `{a}` part is known to call you something."""
    words = [a for a in pv._split(pv._record(voice)["a"]) if a.lower() != "you"]
    said = re.compile(rf", (?:{'|'.join(map(re.escape, words))})\b(?![-'])")
    built = [line for line in persona_build.greetings((voice,), "morning") if said.search(line)]
    assert built
    for line in built:
        assert address.addressed(line), line


@pytest.mark.parametrize(("phrase", "append", "expect"), [
    ("Nice to see you, traveller", True, "Nice to see you, Brayden."),
    ("Nice to see you, traveller", False, "Nice to see you, traveller."),
    ("Mid-afternoon. There, dear one", True, "Mid-afternoon. There, Brayden."),
    ("Mid-afternoon. There, dear one", False, "Mid-afternoon. There, dear one."),
    ("Ahoy, matey. Good morning", True, "Ahoy. Good morning, Brayden."),
    ("Good morning", True, "Good morning, Brayden."),
    ("Good morning", False, "Good morning."),
])
def test_the_owner_screenshots(phrase, append, expect):
    """"Nice to see you, traveller, Brayden." and "Mid-afternoon. Easy, dear one, Brayden." (2026-12-13):
    one address, the name on a named greeting and the persona's word on the rest."""
    said, add = address.one_address(phrase, NAME, append)
    assert _banner(said, ".", add, NAME) == expect


#: Adverbs and verbs that want a clause after them: "Easy, dear one" read as a fragment.
FRAGMENT_LEADS = re.compile(r"(?:^|\. )(?:Easy|Gently|Softly|Quietly|Swift|Consider|Breaking|Developing|Live|Processing|Notably|Allegedly|Data),")


@pytest.mark.parametrize("voice", pv.NAMES)
def test_no_interjection_reads_as_a_fragment(voice):
    for slot in TIMES:
        for line in _lines(voice, slot):
            assert not FRAGMENT_LEADS.search(line), line


def test_composed_greetings_rotate_clean_for_every_voice():
    now = datetime(2026, 12, 13, 9, 0)
    for persona, prompt in [("Atlas", None), ("Captain", "You are a pirate captain."), ("Wizard", "A wise old wizard, warm."), ("Bob", "Hi {name}")]:
        voice = gv.voice_of(prompt, persona)
        for step in range(24):
            phrase, mark = gv.compose(now, FACTS, voice, step)
            body = routes_insights._one_address({"greeting": phrase, "punctuation": mark, "append_name": step % 3 == 0}, NAME)
            out = _banner(body["greeting"], mark, body["append_name"], NAME)
            assert not BAD.search(out), out
            assert not (NAME in out and address.addressed(out.replace(f", {NAME}", ""))), out


@pytest.mark.parametrize(("model", "expect"), [
    ("Good morning, traveller", "Good morning, Brayden."),
    ("Good morning, traveller, Brayden", "Good morning, Brayden."),
    ("Good morning, Brayden", "Good morning, Brayden."),
])
def test_a_model_greeting_takes_the_same_rule(model, expect):
    """Model on: `_settle_name` says whether to append; `_one_address` then holds it to one address (parity)."""
    settled = routes_insights._settle_name(model, NAME, True)
    assert settled
    body = routes_insights._one_address({"greeting": settled[0], "punctuation": ".", "append_name": settled[1]}, NAME)
    assert _banner(body["greeting"], ".", body["append_name"], NAME) == expect


def test_the_chat_hello_takes_no_name_over_an_address():
    assert address.greet("Good morning, friend. Two notes today.", NAME, []) == "Good morning, friend. Two notes today."
    assert address.greet("Good morning. Two notes today.", NAME, []) == "Good morning, Brayden. Two notes today."


def _note(i: int, day: date, titled: bool) -> dict:
    content = "# Test table note\nWe moved the table into the hall." if titled else "we moved the table into the hall and painted it blue"
    return {"id": i, "content": content, "created_at": f"{day.isoformat()}T09:00:00", "category": "", "tags": []}


@pytest.mark.parametrize("titled", [True, False])
@pytest.mark.parametrize("count", [1, 3])
@pytest.mark.parametrize("back", [0, 1, 9])
def test_the_line_under_the_greeting(titled, count, back):
    notes = [_note(i, TODAY - timedelta(days=back), titled) for i in range(count)]
    for seed in range(12):
        text = composer_voice.today_line(notes, today=TODAY, seed=seed)["text"]
        #: The page joins it to the next fact with a dot and drops its stop (dashboard.js).
        joined = re.sub(r"(?<!\.)\.$", "", text) + " · Pattern: exercise"
        assert not COMMA_TITLE.search(text), text
        assert not BAD.search(joined), joined
        if back == 0 and count > 1:
            assert "today" in text.lower() or "so far" in text.lower() or "page" in text.lower(), text


def test_the_page_drops_a_stop_before_the_dot():
    js = with_pieces("dashboard.js")
    assert 'text.replace(/(?<!\\.)\\.$/, "")' in js
    assert 'bit.textContent = (i ? " · " : "") + (i < bits.length - 1 ? text.replace(' in js


# --- small talk in the persona's voice (the owner 2026-12-13: a Tired Wizard answered "hii" with "Hii.") ---

#: Small talk as typed, with the kind each is read as; the misspelt ones must never come back.
SMALL_TALK = {"hii": "greeting", "heyy": "greeting", "yo": "greeting", "good morning": "morning", "thanks": "thanks",
              "ty": "thanks", "how are you": "how", "hows it going": "how", "bye": "bye", "see ya": "bye"}


#: The person's own spellings, which a reply never says back.
ECHO = re.compile(r"\b(?:hii+|heyy+|ty|hows|ya)\b", re.I)


def _voices() -> list[tuple[str, ...]]:
    return [(n,) for n in pv.NAMES] + [("tired", "wizard"), ("wizard", "tired"), ("grumpy", "pirate")]


def test_the_small_talk_kinds_are_read_as_written():
    from tessellate.ai import composer_smalltalk

    assert {q: composer_smalltalk.social_kind(q) for q in SMALL_TALK} == SMALL_TALK


@pytest.mark.parametrize("names", _voices(), ids="+".join)
def test_every_persona_answers_small_talk_in_its_own_voice(names):
    from tessellate.ai import persona_smalltalk as ps

    for typed, kind in SMALL_TALK.items():
        seen = set()
        for step in range(6):
            said = ps.line(kind, names, typed, [f"r{step}"] * step, f"chat{step}")
            assert said, (names, typed)
            seen.add(said)
            # Never the person's spelling back ("Hii."), never two addresses, no doubled marks.
            assert not ECHO.search(said), (names, typed, said)
            assert not BAD.search(said), (names, said)
            assert not address.addressed(address.unaddressed(said)), (names, said)
            assert "\u2014" not in said and "!" not in said, said
            # In voice: one of the persona's own parts is in it.
            own = {p for n in names for k in ("i", "a", "hello", "c", "b") for p in persona_build._parts(pv.ROLES.get(n) or pv.MOODS[n], k)}
            assert any(p in said for p in own), (names, said)
        assert len(seen) > 1, (names, typed)


def test_atlas_and_personas_off_keep_the_composer_reply():
    from tessellate.ai import persona_smalltalk as ps

    assert ps.line("greeting", ("atlas",), "hii") == "" and ps.line("thanks", (), "ty") == "" and ps.asks(("atlas",)) == []


def test_the_model_hears_the_persona_small_talk_rule():
    from tessellate.ai import persona_smalltalk as ps

    assert len(ps.MODEL_LINE.split()) <= 25 and "persona" in ps.MODEL_LINE
