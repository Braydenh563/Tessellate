"""Tense and frame rewrites: a note's own words put into the past, the present or reported speech (split out of composer_digest_lines, L-world-class-914)."""

from __future__ import annotations

import calendar
import re
from datetime import date
from tessellate.core.lazyre import lazy_compile
from tessellate.ai import (
    composer_ask,
    composer_stale,
    composer_story,
    factgraph,
    realise,
    recognise as recogniser,
)
from tessellate.ai.composer_digest_sentences import (
    _as_you, PHRASES, VOICES, _BASE,
    _NAMES, _SEED, _TODAY, _TURN, _VOICE, _did, _fragment, _fresh, _lead_day,
)
from tessellate.ai.composer_digest_words import _CALENDAR_WORD, _LEAD_VERBS, _NOUN_AFTER, _verb_led


#: A note's own plural "we" and "our": said by the writer, so kept as reported speech.
_WE = lazy_compile(r"(?:we|we're|we've|we'd|we'll|our|us)\b", re.I)


#: Verbs a note opens a line with when it tells what to do ("Bake at 230C",
#: "feed the starter"): the person's note-to-self, never what they did.
_IMPERATIVES = frozenset("""
bake keep mix stir add cook heat boil simmer chop slice cut preheat rest let leave serve fold knead whisk pour season taste
rinse drain soak toast roast fry grill steam blend squat press lift stretch
""".split()) | _LEAD_VERBS


#: A weekday the app pinned to its date ("Saturday 3 October"): inside a
#: quotation it is the note's own words, so the date goes outside it.
_PINNED_DAY = lazy_compile(rf"\b((?:Mon|Tues|Wednes|Thurs|Fri|Satur|Sun)day) (\d{{1,2}} (?:{'|'.join(composer_ask._MONTHS)})(?: \d{{4}})?)\b")  # noqa: SLF001


def _unpinned(said: str) -> tuple[str, str]:
    """`said` with each pinned weekday back as the note wrote it, and the
    asides that give the dates: ("Saturday long run", ", the Saturday being 3 October")."""
    pins = _PINNED_DAY.findall(said)
    if not pins:
        return said, ""
    plain = _PINNED_DAY.sub(r"\1", said)
    return plain, ", " + " and ".join(f"the {day} being {date}" for day, date in dict.fromkeys(pins))


_SHIFTED = lazy_compile(r"\byou(?:r|rs|rself|'re|'ve|'ll|'d)?\b", re.I)


def _wrote(body: str, i: int) -> str:
    """`body`, words of the note with no subject of their own, after a verb
    of writing that does not change who they are about (audit 1030 Z1, Z2):
    "we talked about" is the writer's "we", so it is reported; "slept badly"
    is what the writer did; "Bake at 230C" is a note-to-self, quoted; a noun
    phrase is simply what was noted. Never a raw fragment after "you
    jotted down"."""
    first = (re.match(r"[A-Za-z][\w'-]*", body) or [""])[0]
    if _WE.match(body):
        return _REPORTS[i % len(_REPORTS)] + body[:1].lower() + body[1:]
    if first and (_did(first) or _past_verb(first)):
        return _as_you(body)
    if _CALENDAR_WORD.match(first.capitalize()) or (first.lower() in _IMPERATIVES and not (len(body.split()) >= 2 and body.split()[1].lower() in _NOUN_AFTER)):
        #: Quoted as written, capital and all: it is the note's sentence.
        said = _DAY_NAME.sub(lambda m: m.group(0).capitalize(), body[:1].upper() + body[1:].rstrip("."))
        if _SHIFTED.search(said):
            #: Already said in the reader's words ("We ship Friday??" as "Friday, you ship?"):
            #: no longer the note's own, so reported, never put inside quote marks (L-chat-330).
            return _REPORTS[i % len(_REPORTS)] + said.rstrip("?!. ")
        said, pinned = _unpinned(said)
        return f"{_QUOTED_AS[i % len(_QUOTED_AS)]} “{composer_story.clipped(said, 30)}”{pinned}"
    #: A noun phrase is what the note says, not a speech act ("You jotted
    #: down Dentist appointment on 4 November": audit 1031 C32). The quote
    #: is the note, so no unnamed "Your note says" (INBOX 1512).
    return f"{_QUOTED_AS[i % len(_QUOTED_AS)]} “{composer_story.clipped(body[:1].upper() + body[1:].rstrip('.'), 30)}”"


#: A note's own words quoted whole, with the one plain verb (fable-composer-1110 F7: a rotation of verbs read as a table).
_QUOTED_AS = ("you wrote",)


def _past_verb(word: str) -> bool:
    """An irregular past ("slept", "ate", "met") a diary line opens with."""

    factgraph._tables()  # noqa: SLF001
    return word.lower() in factgraph._PAST  # noqa: SLF001


#: **A dated line reports what the note said then** (B85; BACKLOG INBOX 1299,
#: the owner: "it probably should have said instead 'A week on, by 9 August,
#: you mentioned that you had just recently begun playing League of
#: Legends'"). A clause in the present, or one pinned to its note's own day
#: ("just", "recently"), is true of that day, not of today: after "by 9
#: August," it is said as reported speech, one tense back. A plain past
#: ("you bought a headset") is already the day's and stays as it is.
_NOW_WORDS = lazy_compile(r"\b(?:just|recently|currently|now|at the moment|these days|so far|lately)\b", re.I)


_PRESENT = lazy_compile(r"\byou(?:'re|'ve| are| have| am| can| will| don't| do not| need| want| feel| think| like| love| hate| know)\b", re.I)


_BACKSHIFT = (
    (re.compile(r"\byou're\b"), "you were"), (re.compile(r"\byou are\b"), "you were"),
    (re.compile(r"\byou haven'?t\b"), "you hadn't"), (re.compile(r"\byou've\b"), "you had"), (re.compile(r"\byou have\b"), "you had"),
    (re.compile(r"\byou can\b"), "you could"), (re.compile(r"\byou will\b"), "you would"),
    (re.compile(r"\byou don't\b"), "you didn't"), (re.compile(r"\byou do not\b"), "you did not"),
    (re.compile(r"\byou (need|want|feel|think|like|love|hate|know)\b"),
     lambda m: "you " + {"need": "needed", "want": "wanted", "feel": "felt", "think": "thought", "like": "liked",
                         "love": "loved", "hate": "hated", "know": "knew"}[m.group(1)]),
    #: "..., it is $129 right now" told later: "and it was $129 at the time".
    (re.compile(r", it(?:'s| is)\b"), ", and it was"), (re.compile(r"\bright now\b"), "at the time"),
)


_PAST_PARTICIPLE = {
    "began": "begun", "went": "gone", "saw": "seen", "took": "taken", "did": "done", "wrote": "written",
    "ate": "eaten", "gave": "given", "came": "come", "ran": "run", "drove": "driven", "rode": "ridden",
    "swam": "swum", "sang": "sung", "drank": "drunk", "spoke": "spoken", "broke": "broken", "chose": "chosen",
    "forgot": "forgotten", "knew": "known", "grew": "grown", "threw": "thrown", "flew": "flown", "fell": "fallen",
    "became": "become", "wore": "worn", "hid": "hidden", "woke": "woken", "froze": "frozen", "stole": "stolen",
}


_HAD_PAST = lazy_compile(r"^you((?: (?:just|recently|only|finally|already|also|actually))*) ([a-z]+ed|" + "|".join(_PAST_PARTICIPLE) + r"|bought|felt|made|found|left|met|paid|sent|spent|told|thought|heard|kept|lost|read|said|sat|slept|stood|taught|won|built|got|put|set|cut|hit|quit)\b")


#: A clause whose own verb is a plain present the backshift does not turn
#: ("you interrupt", "you get"), not "you're", "you have", "you want".
_HABIT = lazy_compile(
    r"^you (?!(?:are|have|can|will|don't|do|need|want|feel|think|like|love|hate|know|am|were|was|had|did|just|recently|"
    r"currently|now|still|also|only|finally|already|actually)\b)(?![a-z]+ed\b)[a-z]+\b(?!')",
)


_REPORTS = ("you mentioned that ", "you wrote that ", "you noted that ", "you said that ", "you recorded that ",
            "you put down that ", "you jotted down that ", "your note said that ")


def _reported(body: str, i: int, written: date | None = None) -> str:
    """`body`, a clause of the person's own under a dated lead, as reported
    speech when it is in the present or pinned to its note's day; as it is
    otherwise. The reporting verb turns with the line (`i`)."""
    if not re.match(r"you\b", body) or not (_NOW_WORDS.search(body) or _PRESENT.search(body)):
        return body
    if _HABIT.match(body) or _fresh(written):
        #: "you interrupt when you're nervous": a habit, true then and now,
        #: is reported as it was written; shifting only its "you're" gave
        #: "you interrupt when you were nervous" (INBOX 1301 D5).
        return _REPORTS[i % len(_REPORTS)] + body
    said = body
    past = _HAD_PAST.match(said)
    if past and not _PRESENT.match(said):
        verb = past.group(2)
        said = f"you had{past.group(1)} {_PAST_PARTICIPLE.get(verb, verb)}" + said[past.end():]
    #: The note's later sentences were written that day too ("You need to
    #: finish your IT assignment, which is due on Friday"): shifted alike.
    head, *rest = re.split(r"(?<=[.!?]) (?=You\b)", said)
    said = " ".join([_backshift(head)] + ["Y" + _backshift("y" + more[1:])[1:] for more in rest])
    return _REPORTS[i % len(_REPORTS)] + said


def _backshift(said: str) -> str:
    for pattern, repl in _BACKSHIFT:
        said = pattern.sub(repl, said)
    return recogniser.as_of_then(said)


_ORDINALS = ("first", "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth", "ninth", "tenth")


_PLACE_NOUN = lazy_compile(r"^(library|gym|pool|office|park|bus|train|cafe|range|studio|lab|track|beach)\b", re.I)


_LIFT = lazy_compile(r"^(squats?|bench(?: press(?:es)?)?|deadlifts?|rows?|overhead press(?:es)?|presses|curls?|lunges?)\s+(up to\s+)?(\d.+)$", re.I)


_LIFTED = {"squat": "squatted", "bench": "benched", "deadlift": "deadlifted", "row": "rowed", "overhead": "overhead pressed", "press": "pressed", "curl": "curled", "lunge": "lunged"}


#: "Back in July, ..." is a day said first (INBOX 1483), not how a back felt.
_BODY_PART = lazy_compile(r"^(?!back in\b)(knees?|back|shoulders?|legs?|arms?|ankles?|hips?|wrists?|neck|feet|foot|hamstrings?|calves|elbows?)\b", re.I)


_PLANNED_FOR = re.compile(r"^\s*(\S+(?:\s+\S+)*?)\s+(planned|booked|set|moved|pencilled in)\s+(for|to)\s+(.+)$", re.I)


#: A day's shorthand is a line or two; `_PLANNED_FOR` retries `(.+)$` at every "planned for" and each try runs to
#: the line end, so it is only offered a body this short (review 1109: 50,000 characters took 0.4 s).
PLANNED_MAX = 1000


_WEEKDAY_WORD = lazy_compile(r"\b(Mon|Tues|Wednes|Thurs|Fri|Satur|Sun)day\b")


def _day_clause(body: str) -> str | None:
    """A day's shorthand as the person's own clause, or None when it is not
    one of the shapes read here: a plan ("Lisbon trip planned for May"), a
    lift log ("squats 80 kg for 5, bench 60 kg for 5"), how a body part felt,
    and "going Monday and Friday"."""
    planned = _PLANNED_FOR.match(body) if len(body) <= PLANNED_MAX else None
    if planned:
        thing = _fragment(planned.group(1), _NAMES.get())
        return f"you {planned.group(2).lower()} the {thing} {planned.group(3).lower()} {planned.group(4)}"
    if _BODY_PART.match(body):
        return f"your {body[0].lower() + body[1:]}"
    going = re.match(r"^going\s+((?:on\s+)?(?:Mon|Tues|Wednes|Thurs|Fri|Satur|Sun)day\b.*)$", body)
    if going:
        days = _WEEKDAY_WORD.sub(lambda m: m.group(0) + "s", going.group(1).removeprefix("on "))
        return f"you were going on {days}"
    lifts = [_LIFT.match(p.strip()) for p in re.split(r",(?!\d)\s*(?:and\s+)?|\s+and\s+", body) if p.strip()]
    if lifts and all(lifts):
        said = []
        for n, m in enumerate(lifts):
            stem = m.group(1).lower().split()[0].rstrip("s") if not m.group(1).lower().startswith("press") else "press"
            if m.group(2):
                said.append(("your " if n == 0 else "") + f"{stem} was up to {m.group(3)}")
            else:
                said.append(("you " if n == 0 else "") + f"{_LIFTED.get(stem, stem)} {m.group(3)}")
        return realise.join_items(said)
    return None


def _pick(key: str, i: int) -> str:
    """One wording of `key`, turned by the paragraph so neighbours differ."""
    said = VOICES.get(_VOICE.get(), {}).get(key) or _BASE[key]
    return said[(_SEED.get() + _TURN.get() + i) % len(said)] if isinstance(said, tuple) else said


def _heading_said(label: str) -> str:
    """"Psych lecture 1" as "first psych lecture"; "Data Structures lab" kept
    in its own capitals where they are a name."""
    numbered = re.match(r"^(.*?\S)\s+(\d{1,2})$", label.strip())
    if numbered and 1 <= int(numbered.group(2)) <= len(_ORDINALS):
        return f"{_ORDINALS[int(numbered.group(2)) - 1]} {_fragment(numbered.group(1), _NAMES.get())}"
    #: "League of Legends", "Gym Routine Overview": a later capital marks a
    #: name, kept whole (INBOX 1310: "Your league of Legends note").
    if any(w[:1].isupper() for w in label.split()[1:3]):
        return label.strip()
    return _fragment(label.strip(), _NAMES.get())


def _said_in_a_frame(text: str) -> str:
    """A name or a clause put after other words, lower case only where its
    first word is a plain dictionary word (`composer_frame.bind_lower`)."""
    if any(w[:1].isupper() for w in text.split()[1:3]):
        return text
    return _fragment(text.strip(), _NAMES.get())


def _past(body: str) -> str:
    """A note's present said from later: "you're still shaky" was then."""
    body = re.sub(r"\byou're\b", "you were", body)
    body = re.sub(r"\byou are\b", "you were", body)
    body = re.sub(r", it(?:'s| is)\b", ", and it was", body)
    body = re.sub(r"\bright now\b", "at the time", body)
    return re.sub(r"\byou were going to\b", "you planned to", body)


_FINITE = lazy_compile(r"\b(?:is|was|are|were|has|had|have|will|can|felt|looks?|seems?)\b", re.I)


_CLAUSE_SPLICE = lazy_compile(r", (?=(?:the|my|your|it|his|her|their)\b[^,]*\b(?:was|is|were|are)\b)", re.I)


def _noted_sentence(body: str, first: bool) -> str:
    """A sentence under a note's heading, never read as a list (INBOX 1310):
    "Your movie review note says Dune Part Two was stunning", "Your League of
    Legends note says your mains are ...", "Your Pokemon image note is your
    favourite card scan"; "" for a body that is a list."""
    finite = bool(_FINITE.search(body))
    if re.match(r"you\b", body, re.I) or not (finite or re.match(r"your\b", body, re.I)):
        return ""
    #: "Dune was stunning, the sound was huge": two clauses, one "and".
    body = _CLAUSE_SPLICE.sub(", and ", body)
    if not first:
        return "it says " + body
    return ("says " if finite else "is ") + body


_LABELLED = lazy_compile(r"[A-Z][^:.!?\n]{0,60}:\s+\S")


def _clause_of_frame(body: str, frame: str, i: int, first: bool) -> str:
    """The clause a body gets from the frame alone, once no task or doing claimed it."""
    if frame == "heard":
        return f"{_pick('learned', i)} {body}"
    #: "Wedding table 4: Anna, Tom and Sara" is a label and its value: said as written, its commas kept (R3-12).
    if frame in ("planned", "noted") and _LABELLED.match(body):
        return _wrote(body, i)
    if frame in ("planned", "noted") and re.search(r",\s*(?:he|she|it|they|we|i)\b", body, re.I):
        #: "nothing, he's my boss" is one remark, not a list to join with "and" (R9-4).
        return ("has " if first else "it has ") + body
    if frame in ("planned", "noted") and _verb_led(body):
        #: "Photos: Back up the photo files monthly" is a note to self, never "has back up ..." (L-chat-660).
        return f"{_pick('reminded', i)} {body[0].lower() + body[1:]}"
    if frame in ("planned", "noted"):
        items = [("the " + p if _PLACE_NOUN.match(p) else p) for p in re.split(r",(?!\d)\s*(?:and\s+)?", body) if p]
        return ("has " if first else "it has ") + realise.join_items(items)
    return _wrote(body, i)


#: The composer's grammar pass (INBOX 1299): closed lists, no model. Words
#: the person wrote are never touched: quoted spans, links, addresses, file
#: names and a joke's or quote's own sentences are set aside first.
#: Spelled for writing capitals, never read into a date (that is
#: `ai/recognise.py`'s), so they come from the calendar module.
_WEEKDAY_WORDS = frozenset(name.lower() for name in calendar.day_name)


_WEEKDAYS = "|".join(sorted(_WEEKDAY_WORDS))


#: "may" and "march" are also words: they are months only beside a day number.
_MONTH_NAMES = "january|february|april|june|july|august|september|october|november|december"


_DAY_NAME = lazy_compile(rf"\b(?:{_WEEKDAYS}|{_MONTH_NAMES})\b", re.I)



def said_then(view, body: str, today: date) -> tuple[str, str]:  # noqa: ANN001
    """(line, the words its row cites): a fact led by the day its note was written. A note's moment is told
    as of that day, "On 4 November, you wrote that you were spending the weekend relaxing" (the owner,
    2026-12-13: "I was doing that back in november ... but Im not now doing it"). The day is said whatever
    the question asked: without it the line is false."""
    lead = _lead_day(view.written, today)
    first = re.match(r"[A-Za-z]+", body)
    #: "Finished your final assignment": the diary line's subject is the writer.
    body = _as_you(body) if first and _did(first.group(0)) else body
    if not composer_stale.stale(body, view.written, today):
        said = composer_stale.natural(_fragment(body, _NAMES.get())).rstrip(" .")
        return f"{lead}{said}.", said
    said = _fragment(composer_stale.natural(composer_stale.as_then(body, view.written, today, _backshift)), _NAMES.get()).rstrip(" .")
    #: "Currently reading Wolf Hall" loses its "currently": "you were reading Wolf Hall", never "that reading".
    said = re.sub(r"^(?=[a-z]+ing\b)", "you were ", said)
    #: "much better now" has no subject to report: "you wrote that much better" is not English, so the
    #: person's own words are quoted, their "now" plainly theirs.
    if not _HAS_SUBJECT.match(said):
        own = body.strip().rstrip(".")
        said = f"you wrote “{own}”"
        return f"{lead}{said}.", said
    return f"{lead}you wrote that {said}.", said


_HAS_SUBJECT = lazy_compile(r"(?:you|your|i|my|it|its|the|they|their|he|his|she|her|we|our|a|an|this|that|these|those|there|[A-Z])\b", re.I)


def said_as_then(said: str, line_body: str, heading, label, days, written, by_day) -> tuple:  # noqa: ANN001
    """A digest line that says its day ("**4 November:**"), or the "**Also:**" after one, tells a stale moment as
    that day's: "Right now you are on chapter 4" of a note weeks old is "you were on chapter 4"."""
    today = by_day or _TODAY.get()
    if heading or not (label in days or label == PHRASES["also"]) or not composer_stale.stale(said, written, today):
        return said, line_body, heading
    said = composer_stale.natural(composer_stale.as_then(said, written, today, _backshift))
    return said, said, heading


_PRONOUNS = frozenset("her his him she he they them their its".split())


def said_before(f, asks: set, question: str) -> bool:  # noqa: ANN001
    """"what did Karen ask me to do" is the line that says she asked, not "Ask Karen two weeks ahead"."""
    return bool(asks) and _ASKED_PAST.search(question or "") is not None and any(w != _unpast(w) and _unpast(w) in asks for w in f.sentence.words)


def right_way(f, question: str) -> bool:  # noqa: ANN001
    """"what do I owe" is "I owe Priya 20", not "Tom owes me 50": the asker is not on the far side of the verb."""
    asked = _DOER.search(question or "")
    if not asked:
        return True
    said = [w.lower() for w in re.findall(r"[\w'’]+", f.sentence.text)]
    verb = asked["verb"].lower()
    at = next((i for i, w in enumerate(said) if w.startswith(verb[:-1] if verb.endswith("e") else verb)), None)
    return at is None or not (set(said[at + 1:]) & {"me", "us"} and not set(said[:at]) & {"i", "we", "you"})


_DOER = re.compile(r"\b(?:do|did|will|should|can)\s+(?:i|we)\s+(?P<verb>[a-z]{3,})\b", re.I)


def _unpast(word: str) -> str:
    """"asked" is "ask", "booked" is "book": the stemmer keeps the past tense whole."""
    return word[:-2] if word.endswith("ed") and len(word) > 4 else word


_ASKED_PAST = re.compile(r"\bdid\b", re.I)


def _says_the_ask(f, words: set, asks: set, stems: set, predicate: frozenset | set = frozenset()) -> bool:  # noqa: ANN001, B008
    """The sentence that holds the ask's own verb, in a note that holds the rest of the subject (R9-2), or the
    word a "why is my bread dense" asks the reason of (R9-2)."""
    if any(composer_ask._holds(st, words) for st in predicate):
        return True
    #: "Karen asked me to send the roster" says "what did Karen ask" (the 200-question set, L-chat-980).
    words = words | {_unpast(w) for w in words}
    if not asks or not any(composer_ask._holds(st, words) for st in asks):
        return False
    #: "what does mum want for her birthday": "her" is mum, not a word the note must hold.
    return all(composer_ask._holds(st, f.view.words | f.view.title_words | f.view.filed_words) for st in stems - asks - _PRONOUNS)
