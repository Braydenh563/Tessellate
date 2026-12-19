"""L-chat-765: every persona greeting is a whole sentence, never a product of parts.

Seen on the dashboard (the owner's audit, 2026-12-19): "Tea and biscuits. Nice,
Brayden." and "Yawn, Brayden." were a time phrase, an interjection and an
address joined by machine. A greeting now is a reviewed sentence or one
sentence template with a single address slot (`greeting_hand`); this lints
every line of every voice, and the shapes the fragment builder made.
"""

from __future__ import annotations

import re

import pytest

from tessellate.ai import greeting_hand as gh
from tessellate.ai import greeting_voice_tables as tables
from tessellate.ai import persona_build, persona_smalltalk
from tessellate.ai import persona_voices as pv

#: Words that make a clause: a line with none of these (or a greeting form) is a phrase, not a sentence.
VERBISH = frozenset(
    "is are was am be been being has have had do does did will would can could let's let come comes came welcome welcomes "
    "keep keeps rest make makes take takes sit stand stands see sees hope hopes wish wishes bid extend begin begins began "
    "start starts continue continues proceed waits wait await awaits need needs love loves think thinks know knows go goes "
    "get gets look looks guess guessed said say says tell finish wrap use hold holds rise rises fall falls falls grows grow "
    "settle settles breathe breath review reflect check checks suits suit suffices remain remains endure meet knew foretold "
    "sent brought brings bring carry carries open opens opened lit light lights stir stirs retire retires simmer simmers "
    "greet greets greeting greetings recognises recognise approach reporting loading press loaded joined join sparkling "
    "smiling dozed nodded appears appear arrive arrives arrived returns return returned came missed miss serve served "
    "suppose want stay dawns breaks resumes approaches thickens unfolds gather sinks draws sleep beat drags feels wipe pull hang kick bow enter never step steps settle hello hi pleased happy glad ready proud welcome's it's you're i'm there's here's".split()
)
#: Whole greetings that need no verb ("Good evening, matey.", "Ahoy, captain.").
GREETING_FORM = re.compile(
    r"^(good (?:morning|afternoon|evening|day|night|morrow)|hello|hi|hey|welcome|ahoy|greetings|salutations|hail|peace|attention|"
    r"well met|howdy|fair winds|a (?:very )?(?:gentle |good |pleasant |late |early )*(?:morning|afternoon|evening|day)|nice to see you|good to see you|morning|evening)\b",
    re.I,
)


def _words(text: str) -> list[str]:
    return re.findall(r"[a-z']+", text.lower())


def sentence_problems(line: str) -> list[str]:
    """What is wrong with one greeting line, as short reasons; empty when it is a sentence."""
    found: list[str] = []
    if not line[:1].isupper():
        found.append("does not start with a capital")
    if line[-1:] not in (".", "?"):
        found.append("does not end with . or ?")
    if "!" in line or "\u2014" in line or "\u2013" in line:
        found.append("has an exclamation mark or a dash")
    if re.search(r"[\d:{}]", line):
        found.append("has a digit, a colon or an open slot")
    words = _words(line)
    if len(words) < 2 and not (words and words[0] in {"welcome", "hello", "hi", "greetings", "salutations"}):
        found.append("is one word")
    #: Each sentence of the line stands alone: a verb, or a greeting form ("Good evening, matey").
    for part in re.split(r"(?<=[.?])\s+", line):
        head = part.rstrip(".?")
        if GREETING_FORM.match(head):
            continue
        if not VERBISH & set(_words(head)):
            #: "Yawn, Brayden." "Interesting, lazy afternoon." "Tea and biscuits.": a phrase, then an address or nothing.
            found.append(f"{part!r} has no verb and is no greeting form")
    return found


def _every_line() -> list[tuple[str, str]]:
    out = [(f"{name} {slot}", line) for name, slots in tables.SLOTS.items() for slot, lines in slots.items() for line in lines]
    out += [(f"{name} any", line) for name, lines in tables.ANY.items() for line in lines]
    return out


def test_every_greeting_line_is_a_sentence():
    bad = [(label, line, why) for label, line in _every_line() if (why := sentence_problems(line))]
    assert not bad, bad[:10]


def test_the_lint_catches_what_the_fragment_builder_made():
    for line in ("Tea and biscuits. Nice, Brayden.", "Almost midnight. Interesting, colleague.", "Yawn, Brayden.", "Moonlit hours. Nice, superstar.",
                 "Late now. Ah, you.", "Aw, Brayden.", "Interesting, lazy afternoon.", "Yawn, sleepyhead", "good morning, matey.", "Good morning, matey!", "Up late. Still awake."):
        assert sentence_problems(line), line
    for line in ("Good evening, matey.", "Ahoy, the night watch is yours, matey.", "Welcome back.", "What shall we look up?", "I am glad you came."):
        assert not sentence_problems(line), line


def test_the_fragment_builder_is_gone():
    assert not hasattr(persona_build, "greetings") and not hasattr(persona_build, "GREETING_FRAMES")
    assert not hasattr(pv, "slot_lines") and not hasattr(pv, "any_lines")


def test_a_template_has_one_slot_and_a_voice_never_says_two_addresses():
    for templates in (*gh.SLOT_TEMPLATES.values(), gh.ANY_TEMPLATES):
        for template in templates:
            assert template.count("{a}") == 1 and template.endswith(", {a}."), template
            assert not sentence_problems(template.format(a="matey")), template


def test_every_built_in_persona_slot_has_several_hand_lines():
    for name in ("coach", "analyst"):
        for slot in gh._T:
            assert len(gh.HAND_SLOTS[name][slot]) >= 3, (name, slot)
        assert len(gh.HAND_ANY[name]) >= 3, name


@pytest.mark.parametrize("names", [("pirate",), ("pirate", "tired"), ("coach",), ("analyst", "dry")])
def test_the_small_talk_welcome_is_a_sentence(names):
    for hour in (2, 6, 9, 13, 16, 20, 23):
        line = persona_smalltalk.welcome(names, hour, "chat")
        assert line and not sentence_problems(line), (names, hour, line)
