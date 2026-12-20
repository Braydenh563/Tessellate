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

from tessellate.ai import greeting_compose as gc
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
    #: Atlas speaks from `greeting_compose` (L-chat-929): its phrases are stored without the final mark.
    out += [(f"atlas {slot}", f"{phrase}.") for slot, phrases in gc.PHRASES.items() for phrase in phrases]
    out += [(f"atlas weekday {day}", f"{phrase}.") for day, phrases in gc.WEEKDAY_PHRASES.items() for phrase in phrases]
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


# --- review of 87f63a2d: one person, the right hour, no facts, natural names ---

#: Words that speak to a group, or that no one says to a person they welcome.
GROUP = frozenset("team class guys everyone everybody folks viewers crew tribe fans besties lovelies fam crowd patient counsel noob man".split())
#: Words each time of day cannot say: a slot's lines must be true for its whole range.
WRONG_HOUR: dict[str, str] = {
    "small hours": r"evening|dusk|sunset|afternoon|noon|midday|lunch|\bmorning|dawn|sunrise|first light|daybreak|breakfast",
    "early morning": r"evening|night|midnight|dusk|sunset|afternoon|noon|midday|lunch|dawn|sunrise|first light|daybreak|\bbed\b|moon",
    "morning": r"evening|night|dusk|sunset|afternoon|noon|midday|lunch|dawn|sunrise|first light|daybreak|early|\bbed\b|moon",
    "midday": r"morning|evening|night|dusk|sunset|dawn|sunrise|daybreak|breakfast|\bbed\b|moon|early",
    "afternoon": r"morning|evening|night|dusk|sunset|midday|noon|lunch|dawn|sunrise|daybreak|breakfast|\bbed\b|moon|early",
    "evening": r"morning|midday|noon|afternoon|lunch|dawn|sunrise|daybreak|breakfast|\bbed\b|midnight|\bnight\b|early|moon",
    "late evening": r"morning|midday|noon|afternoon|lunch|dawn|sunrise|daybreak|breakfast|early",
}
#: What the app cannot know: no line states a fact about the person's day, notes or past visits.
FACTS = re.compile(
    r"missed you|good work|indexed|totals?\b|traffic|\btally|logged|figures|data pass|baseline|your notes are (?:indexed|ready|in|up)|"
    r"you did|you have (?:done|earned)|(?:figures|totals?|numbers|results) are in|so far|you earned",
    re.I,
)
#: A greeting that ends in a clause, so a name bolted on would read badly.
SPLICE = re.compile(r"^(?:hello|hi|happy \w+|good \w+|welcome|ahoy|do come in|come in)\b[^,]*, (?:i|it|you|we|there) (?:am|is|are|was|will)\b", re.I)


def _tail(line: str) -> str:
    return line.rstrip(".?").rsplit(",", 1)[-1].strip().lower() if "," in line else ""


def _lines_with_slot() -> list[tuple[str, str, str]]:
    own = [(name, slot, line) for name, slots in tables.SLOTS.items() for slot, lines in slots.items() for line in lines]
    return own + [("atlas", slot, f"{phrase}.") for slot, phrases in gc.PHRASES.items() for phrase in phrases]


def test_no_greeting_speaks_to_a_group_or_an_odd_address():
    bad = [(label, line) for label, line in _every_line() if GROUP & set(_words(line))]
    assert not bad, bad[:10]
    plural = [(label, line) for label, line in _every_line() if (t := _tail(line)) and len(t.split()) <= 2 and t.split()[-1].endswith("s") and not t.endswith("ss")]
    assert not plural, plural[:10]


def test_a_voice_keeps_a_singular_address_and_every_voice_has_slot_lines():
    for name in pv.NAMES:
        assert tables._addresses(name), name
        for slot in gh._T:
            assert len(tables.SLOTS[name][slot]) >= 6, (name, slot)
        for address in tables._addresses(name):
            assert not (GROUP & set(_words(address))) and not (address.endswith("s") and not address.endswith("ss")), (name, address)


@pytest.mark.parametrize("slot", gh._T)
def test_a_slots_lines_are_true_for_its_whole_range(slot):
    rx = re.compile(rf"\b(?:{WRONG_HOUR[slot]})\b", re.I)
    bad = [(name, line) for name, s, line in _lines_with_slot() if s == slot and rx.search(line)]
    assert not bad, bad[:10]


def test_no_line_states_a_fact_the_app_cannot_know():
    bad = [(label, line) for label, line in _every_line() if FACTS.search(line)]
    assert not bad, bad[:10]


def test_no_line_is_a_comma_splice_or_a_stranded_hello():
    bad = [(label, line) for label, line in _every_line() if SPLICE.match(line)]
    stranded = [(label, line) for label, line in _every_line() if re.search(r", (?:hello|i think|um)\.$", line)]
    assert not bad and not stranded, (bad[:6], stranded[:6])


def test_a_name_is_added_only_where_it_reads_naturally():
    from tessellate.ai import address

    for line in ("Good morning", "Welcome back", "Hello again", "Good to see you this morning", "Nice to see you"):
        assert address.reads_with_name(line), line
    for line in ("Hello, night owl, I am so glad you came", "It is late, but I am happy you came", "I am glad you came",
                 "Ahoy, the night watch is yours, matey", "The kettle is on and the notes are ready"):
        assert not address.reads_with_name(line), line
    today = __import__("datetime").date(2026, 12, 19)
    address._LAST.update(day=None, named=False)
    assert address.dashboard_append("Brayden", ".", today, "morning", phrase="It is late, but I am happy you came", persona=True) is False
    assert address.dashboard_append("Brayden", ".", today, "morning", phrase="Good morning", persona=True) is True
    address._LAST.update(day=None, named=False)
    assert address.dashboard_append("Brayden", ".", today, "morning", phrase="The day is all yours") is True


@pytest.mark.parametrize("who", ["Helpful Assistants", "Pirate", "Dr Who", "My Team"])
def test_the_own_name_line_reads_right_for_any_name(who):
    from datetime import datetime

    from tessellate.ai import greeting_compose as gc
    from tessellate.ai import greeting_voice as gv

    plain, _ctx = gv._pools(gv.Voice(names=("coach",), who=who), "morning", gc.NotebookFacts(), datetime(2026, 12, 19, 9))
    own = [p + m for p, m in plain if who in p]
    assert own and all(not sentence_problems(line) and not re.search(rf"{who} (?:is|are) ", line) for line in own), own


def test_the_small_talk_welcome_is_never_a_question_and_frames_read_right():
    for name in pv.NAMES:
        for hour, key in ((h, k) for h in (2, 7, 10, 13, 16, 19, 22) for k in ("a", "b", "c", "d", "e")):
            head = persona_smalltalk.welcome((name,), hour, key)
            assert head and head.endswith("."), (name, hour, head)
            framed = " ".join((head, "You have 3 notes due.", "What shall we look up?"))
            assert not re.search(r"[.?] [a-z]", framed) and ".." not in framed, framed


def test_the_dead_slot_machinery_is_gone():
    import inspect

    assert "time" not in inspect.signature(pv.fill).parameters
    assert "t" not in pv._SLOT.pattern and "T" not in pv._SLOT.pattern


def test_atlas_pool_is_whole_sentences_with_several_lines_per_slot():
    for slot, phrases in gc.PHRASES.items():
        assert len(phrases) >= 7, slot
        assert all(not sentence_problems(f"{p}.") for p in phrases), slot
    assert {f"{p}." for p in gc.PHRASES["morning"]} <= {line for _label, line in _every_line()}


def test_every_role_says_its_own_sentence_for_each_hour():
    """L-chat-930: 45 roles, seven hours, 315 hand sentences, none shared between two roles or two hours."""
    from tessellate.ai import greeting_role_hours as hours

    roles = [n for n in pv.ROLES if n not in gh.HAND_SLOTS]
    assert len(roles) == 45 and set(hours.ROLE_HOURS) == set(roles)
    every = [line for role in roles for line in hours.ROLE_HOURS[role]]
    assert len(every) == 315 and len(set(every)) == 315
    for role in roles:
        for i, slot in enumerate(gh._T):
            assert tables.SLOTS[role][slot][0] == hours.ROLE_HOURS[role][i], (role, slot)
