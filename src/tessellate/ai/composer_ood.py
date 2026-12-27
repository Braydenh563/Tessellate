"""Out-of-domain answers (CHAT_PLAN step 11, U18, A25): a question neither the
notes nor the app can answer is told so plainly, a note it shows is called the
closest, and under an act one line says what the app can do (generated from
the act registry, `act_registry.capability_short`).

Two kinds are out of domain. An act the app has no tool for ("call my mum",
"order me a pizza"): a phone assistant's verb, not one of the registry's. And
a question about the world rather than the notebook, said in no one's own
words (no I, my, we, you) and naming none of the notebook's nouns: one whose
typed name the notes shown do not hold ("what's the temperature in Perth"),
a "who did" whose verb no sentence shown says ("who wrote Hamlet"), or a
world topic with nothing found ("who won the football"). A no-answer keeps its
question back last; any other answer keeps its words as they were.
"""

from __future__ import annotations

import re

from tessellate.core.calendar_words import MONTHS_LOWER, WEEKDAYS_LOWER
from tessellate.ai import act_registry, note_rank, personal, realise, recognise
from tessellate.ai.composer_phrases import PHRASES
from tessellate.core.lazyre import lazy_compile

#: Verbs a phone assistant runs and this app has no act for (the registry's
#: verbs are remind, tick, tag, move, make, pin, link...): checked against
#: `act_registry.ACTS` by `tests/test_composer_eval_1113.py`. A setting the app has is its own act ("turn off spell check").
#: "order my documents by words" sorts what the notebook holds; "order me a pizza" is the phone's (L-chat-708).
_SORTED_BY = r"\s+\w+(?:\s+\w+){0,6}?\s+(?:by|in)\s+(?:the\s+)?(?:number of\s+)?(?:words?|length|size|date|title|name|age|tags?)\b"
NOT_AN_ACT = lazy_compile(
    r"^(?:(?:please|can you|could you|would you|will you|go and|just)\s+)*"
    rf"(?:call(?! me\b)|phone|ring|text|e-?mail|message|send|order(?!{_SORTED_BY})|book|buy|purchase|play|stream|"
    rf"(?:turn|switch) (?:on|off)(?!\s+(?:the |my )?(?:{act_registry.SETTING_WORDS})\b)|post|tweet|navigate|drive|pay|transfer)\b",
    re.I,
)
#: Said in the person's own words: about their notebook, not the world.
_PERSONAL = lazy_compile(r"\b(?:i|i'm|i've|i'd|me|my|mine|myself|we|we're|our|ours|us|you|your)\b", re.I)
#: The notebook's own nouns: a question naming one is about the notebook ("how many notes are there").
_NOTEBOOK = lazy_compile(r"\b(?:notes?|notebook|tags?|categor(?:y|ies)|reminders?|boards?|documents?|tasks?|todos?|lists?|meetings?|chats?|atlas|tessellate)\b", re.I)
_QUESTION = lazy_compile(r"^(?:who|what|what's|whats|when|where|which|how|is|are|was|were|will|do|does|did)\b", re.I)
#: "Who wrote Hamlet" asks for a person; "who is Sam" asks about one the notes may name.
_WHO_DID = lazy_compile(r"^who\s+(?!(?:is|was|are|were|am)\b)\w+", re.I)
#: "How do I change my flight": a how-to in the person's own words, whose verb is the world's to answer.
#: Its second group is the thing the how-to is about ("bread" in "how do I make the bread").
_HOW_TO = lazy_compile(r"^how\s+(?:do|can|should|would|could)\s+(?:i|we)\s+(\w+)\s*(?:(?:my|the|a|an|our|some)\s+)?(\w*)", re.I)
#: Looking after a thing names no one doing: any note shown that names the thing is its answer
#: ("how do I look after the fern" shown "Water the fern every Sunday").
_CARE_FOR = lazy_compile(
    r"^how\s+(?:do|can|should|would|could)\s+(?:i|we)\s+(?:look after|care for|take care of|tend to|deal with)\s+(?:(?:my|the|a|an|our|some|this|that)\s+)?(\w+)", re.I
)
_CAPITAL = re.compile(r"(?<!^)(?<![.!?]\s)\b[A-Z][\w']+")
#: A month or a weekday is a date, not a typed name ("what is happening on 24 November", L-chat-557).
_CALENDAR = {*MONTHS_LOWER, *WEEKDAYS_LOWER}
#: A body paragraph that only says nothing was found: the lead's own no already said it (L-chat-557).
_SAYS_NOTHING = lazy_compile(
    r"^(?:i can'?t find anything|(?:there is|there'?s) nothing|nothing (?:i found|in your notes)|none of your notes|"
    r"no note i found|i found no mention|i couldn'?t find anything)\b",
    re.I,
)

#: Topics only the world knows (live scores, trivia): with no name typed, these say a question is about the world.
_WORLD_TOPIC = lazy_compile(
    r"\b(?:football|soccer|cricket|rugby|tennis|league|world cup|olympics|scores?|results? of the|planets?|"
    r"capital of|population of|how (?:tall|high|old|far|big) is|president of|prime minister|stock price|headlines|news today)\b",
    re.I,
)

#: The lines are phrases (`PHRASES`), so the composer's evals read them as its own templates.
PHRASES.update({
    "ood_act": "That is not something this app can do.",
    "ood_world": "Nothing in these notes answers that.",
    "ood_closest": "The closest note I found is shown here.",
    "ood_capability": act_registry.capability_short(),
})


def _shown_text(result: dict, notes: list[dict]) -> str:
    ids = {str(g.get("note_id")) for g in result.get("grounding") or []}
    said = " ".join(str(g.get("sentence") or "") for g in result.get("grounding") or [])
    #: A note's title is part of what it says ("Dr Chen" is the name its office-hours line answers; L-chat-338).
    return (said + " " + " ".join(f"{n.get('title') or ''} {n.get('content') or ''}" for n in notes if str(n.get("id")) in ids)).lower()


def _names(question: str) -> list[str]:
    """The names typed in the question ("Perth", "Arsenal"), not its first word."""
    names = (re.sub(r"['\u2019]s?$", "", m.group(0).lower()) for m in _CAPITAL.finditer(question))
    return [n for n in names if n not in _CALENDAR]


def _verb_unsaid(result: dict, question: str, shown: str) -> bool:
    """A "who did" question whose verb no sentence shown says: "who wrote Hamlet"
    shown "it was Hamlet at the old theatre" (and "who asked for an API" shown
    "three people asked for one" is an answer)."""
    found = _WHO_DID.match(question)
    verb = found.group(0).split()[1].lower() if found else ""
    if not verb or not result.get("grounding") or re.search(rf"\b{re.escape(verb)}", shown):
        return False
    #: A shown sentence that holds every other word of the question and names a person beside it ("with Dr Patel")
    #: is the answer in other words ("who teaches database systems"), not a miss (L-chat-751).
    #: A year the notes lack, or a world topic ("who won the world cup in 2022"), is a fact of the world a note that merely
    #: names the cup cannot give (L-chat-746).
    if _WORLD_TOPIC.search(question) or any(y not in shown for y in re.findall(r"\b(?:1\d|20)\d\d\b", question)):
        return True
    rest = [w for w in re.findall(r"[a-z]{3,}", question[found.end():].lower()) if w not in _SMALL_WORDS]
    named = re.search(r"\b(?:dr|mr|mrs|ms|prof|professor)\.? [a-z]+|\b(?:with|by|taught by) [a-z]+", shown)  # `shown` is lower case
    return not (rest and all(re.search(rf"\b{w}", shown.lower()) for w in rest) and named)


def _titled_for(thing: str, result: dict, notes: list[dict]) -> bool:
    """A note shown whose title or heading names the thing ("# Bread" for "how do I make the bread"):
    a note made for it is its how-to, whatever verb it uses."""
    ids = {str(g.get("note_id")) for g in result.get("grounding") or []}
    for n in notes:
        if str(n.get("id")) in ids:
            heading = (n.get("content") or "").lstrip()
            title = f"{n.get('title') or ''} {heading.split(chr(10), 1)[0] if heading.startswith('#') else ''}".lower()
            if re.search(rf"\b{re.escape(thing)}", title):
                return True
    return False


def _how_to_unsaid(asked: str, result: dict, notes: list[dict]) -> bool:
    """A how-to ("how do I change my flight") whose verb no note shown says: the notes hold
    facts, not the steps, so a quoted note is not its answer (L-chat-370)."""
    found = _HOW_TO.match(asked)
    if not found or not result.get("grounding") or _NOTEBOOK.search(asked):
        return False
    if found.group(2) and _titled_for(found.group(2).lower(), result, notes):
        return False
    if (cared := _CARE_FOR.match(asked)) and re.search(rf"\b{re.escape(cared.group(1).lower())}", _shown_text(result, notes)):
        return False
    return not re.search(rf"\b{re.escape(found.group(1).lower())}", _shown_text(result, notes))


def phone_only(asked: str) -> bool:
    """A phone assistant's verb with no act here; "call Genevieve Gen" is a nickname (`nickname_words`), no call."""
    return bool(NOT_AN_ACT.match(asked)) and not act_registry.names_a_nickname(asked)


def kind(question: str, result: dict, notes: list[dict]) -> str:
    """"act", "world" or "" for an answer that stays as it was."""
    asked = " ".join((question or "").split()).strip(" ?.!")
    if phone_only(asked):
        return "act"
    if ("phrase", "utility_weather") in (result.get("parts") or []) or result.get("text") == PHRASES["utility_weather"]:
        return "world"
    return "world" if _about_the_world(asked, result, notes) else ""


def _about_the_world(asked: str, result: dict, notes: list[dict]) -> bool:
    """A question about the world: in no one's own words, naming none of the notebook's nouns, and
    with a typed name the notes shown lack, a who-did verb unsaid, or a world topic and nothing found."""
    if personal.points_back(asked):
        return False
    if _how_to_unsaid(asked, result, notes):
        return True
    if result.get("shape") == "utility" or _PERSONAL.search(asked) or _NOTEBOOK.search(asked) or not _QUESTION.match(asked):
        return False
    shown = _shown_text(result, notes)
    if _verb_unsaid(result, asked, shown) or any(n not in shown for n in _names(asked)):
        return True
    return bool(_WORLD_TOPIC.search(asked)) and not result.get("grounding")


def _lead_parts(found: str, shown: bool, howto: bool, result: dict) -> list:
    """The answer's opening: the out-of-domain line, the closest notes when shown, then the body."""
    parts = [("template", PHRASES["ood_world"])] if howto else list(result["parts"])
    closest = [("template", " "), ("template", PHRASES["ood_closest"]), ("template", "\n\n")] if shown else []
    if found == "act":
        parts = [("template", PHRASES["ood_act"]), *closest, *parts] if shown else [("template", PHRASES["ood_act"])]
    elif shown:
        parts = [("template", PHRASES["ood_world"]), *closest, *parts]
    elif len(parts) == 1 and "?" in str(parts[0][1]):
        #: A seeded "nothing" line may say no plainly ("I looked, but nothing answers
        #: that"): a world question leads with the plain no and keeps the ask back.
        parts = [("template", PHRASES["ood_world"]), ("template", " "), ("template", str(parts[0][1]).rsplit(". ", 1)[-1])]
    return parts


_SMALL_WORDS = frozenset("who what when where which how is are was were will do does did the a an of in on at to for and or it this that".split())


def _barely_shared(question: str, result: dict, notes: list[dict]) -> bool:
    """True when the question names three or more things and the shown notes hold at most one of them."""
    words = {w for w in re.findall(r"[a-z]+", question.lower()) if w not in _SMALL_WORDS and len(w) > 2}
    shown = _shown_text(result, notes)
    return len(words) >= 3 and sum(1 for w in words if re.search(rf"\b{w}", shown)) <= 1


def _says_any(question: str, result: dict, notes: list[dict]) -> bool:
    """Whether the shown notes hold a word of what was asked for."""
    shown = _shown_text(result, notes)
    return any(re.search(rf"\b{w}", shown) for w in re.findall(r"[a-z]{3,}", question.lower()) if w not in _SMALL_WORDS | {"some", "any", "you", "please"})


def _without_second_no(parts: list) -> list:
    """The answer with any paragraph after the first that only says nothing was found dropped:
    one fallback per answer, the lead's own line is the floor (L-chat-557)."""
    paras: list[list] = [[]]
    for part in parts:
        paras[-1].append(part)
        if part == ("template", "\n\n"):
            paras.append([])

    def says_nothing(para: list) -> bool:
        plain = all(p[0] in ("template", "asked") for p in para)
        return plain and bool(_SAYS_NOTHING.match("".join(str(p[1]) for p in para).strip()))

    return [p for k, para in enumerate(paras) if not (k and says_nothing(para)) for p in para]


def framed(question: str, result: dict, notes: list[dict]) -> dict:
    """The answer, framed as out of domain when it is (see the module's text)."""
    found = kind(question, result, notes)
    if not found or not result.get("parts"):
        return result
    #: A how-to the notes cannot answer says so and shows no note: a fact is not its steps (L-chat-370).
    howto = found == "world" and _how_to_unsaid(" ".join(question.split()).strip(" ?.!"), result, notes)
    shown = bool(result.get("grounding")) and not howto
    if shown and found == "world" and _barely_shared(question, result, notes):
        #: "who won the world cup" is not near "1 cup flour": one shared word of three is no closest note (L-chat-470).
        shown, result = False, {**result, "grounding": [], "parts": [("template", PHRASES["ood_world"])]}
    if shown and found == "act" and not _says_any(NOT_AN_ACT.sub("", " ".join(question.split()), count=1), result, notes):
        shown, result = False, {**result, "grounding": []}  # "play some music" is not near a note on a guitar
    parts = _without_second_no(_lead_parts(found, shown, howto, result))
    #: What the app can do answers "order me a pizza"; under "who is Zed" it is a tour nobody asked for (L-chat-8503).
    if found == "act":
        parts = [*parts, ("template", "\n\n" if shown else " "), ("template", PHRASES["ood_capability"])]
    return {**result, "parts": parts, "text": realise.parts_text(parts, recognise._reads_month_first(None)), "out_of_domain": found, "steps_unsaid": howto}


def of_the_note_in_hand(question: str, result: dict, notes: list[dict]) -> bool:
    """"who with", "when is she coming": the attached notes are all there is, the question points at them or
    names nothing, and the answer found nothing in them."""
    if not notes or not all(note.get("attached") for note in notes) or not (result.get("missed") or kind(question, result, notes)):
        return False
    return note_rank.points(question) or not note_rank.asked_about(question)


#: A note this short is read out whole: the fact asked may be in its second sentence.
_WHOLE_CHARS = 300


def its_words(result: dict, notes: list[dict], *, month_first: bool) -> dict:
    """`result` answering with the attached notes' own words, whole where short, each cited."""
    parts: list[tuple] = [("template", "From what you attached: ")]
    for note in notes:
        text = " ".join(str(note.get("content") or "").split())
        parts.append(("quote", text if len(text) <= _WHOLE_CHARS else text[:_WHOLE_CHARS].rsplit(" ", 1)[0] + " …", note["id"]))
        parts.append(("template", " "))
    parts.pop()
    return {**result, "parts": parts, "text": realise.parts_text(parts, month_first), "missed": False, "shape": "what"}
