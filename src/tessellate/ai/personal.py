"""Personal and random questions, answered with no model.

The owner, 2026-10-11: "Can the composer answer personal questions or any
other random questions??". Three kinds:

- **About the person**, from what their notes say of them in the first
  person: where they live, their work, birthday and age, favourites, the
  people and pets they name ("my sister Jess"), what they are learning, and
  all of it at once for "what do you know about me". Each answer is the
  fact said back with the day of its note and one source mark; a fact the
  notes do not hold is said plainly, with what they do hold beside it.
- **About the assistant** ("do you have feelings", "who made you", "what's
  your favourite colour"): a short, true line in its own voice.
- **General knowledge** ("what's the capital of France") with nothing in the
  notes and no web search: said honestly, never invented.

Every sentence is a note's own fact or the app's joining words (CHAT_PLAN
decision 33). The gold is `fixtures/composer/personal_1011.json`.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import date, datetime

from tessellate.ai import realise
from tessellate.core import clock, first_line, text_memo
from tessellate.core.calendar_words import day_said
from tessellate.core.lazyre import lazy_compile
from tessellate.core.sentence_end import SENTENCE_END

_REL = (
    r"sister|brother|mum|mom|mother|dad|father|partner|wife|husband|boyfriend|girlfriend|son|daughter|"
    r"best friend|friend|boss|flatmate|roommate|housemate|cousin|aunt|uncle|nan|nana|grandma|grandpa|"
    r"dog|cat|puppy|kitten|pet|bird|rabbit|fish"
)
_PETS = frozenset("dog cat puppy kitten pet bird rabbit fish".split())
_STOP = r"(?=\s+(?:and|but|so|because)\b|[,.;!?]|$)"


@dataclass
class Fact:
    """One thing a note says of the person: the line said back, the note,
    the sentence it came from."""

    key: str
    said: str
    value: str
    note: dict
    source: str


#: What a note says of its writer, each as (key, pattern, how it is said).
_READERS: tuple[tuple[str, re.Pattern, Callable[[re.Match], tuple[str, str]]], ...] = (
    ("live", lazy_compile(r"\bI (?:live|am living|'m living|moved) (?:in|to) ([A-Z][\w'-]*(?:,? [A-Z][\w'-]*)*)"),
     lambda m: (f"you live in {m.group(1)}", m.group(1))),
    ("work", lazy_compile(r"\bI work ((?:part[- ]time |full[- ]time |casually )?(?:as|at|for|in) [^,.;!?]+?)" + _STOP, re.I),
     lambda m: (f"you work {m.group(1)}", m.group(1))),
    ("work", lazy_compile(r"\bmy job is ([^,.;!?]+?)" + _STOP, re.I), lambda m: (f"your job is {m.group(1)}", m.group(1))),
    ("birthday", lazy_compile(r"\bmy (?:birthday|bday) is (?:on )?([^,.;!?]+?)" + _STOP, re.I),
     lambda m: (f"your birthday is {m.group(1)}", m.group(1))),
    #: "a gift from Priya on my birthday, 3 May": the date after the phrase is the birthday (L-chat-323).
    ("birthday", lazy_compile(r"\bon my (?:birthday|bday),? ((?:\d{1,2}(?:st|nd|rd|th)? [A-Z][a-z]{2,8})|(?:[A-Z][a-z]{2,8} \d{1,2}(?:st|nd|rd|th)?))\b"),
     lambda m: (f"your birthday is {m.group(1)}", m.group(1))),
    ("born", lazy_compile(r"\bI was born (?:on |in )?([^,.;!?]+?)" + _STOP, re.I), lambda m: (f"you were born {m.group(1)}", m.group(1))),
    ("favourite", lazy_compile(r"\b(?:my )?fav(?:ou?rite)? ([a-z]+(?: [a-z]+)?) (?:is|are) ([^,.;!?]+?)" + _STOP, re.I),
     lambda m: (f"your favourite {m.group(1).lower()} is {m.group(2)}", f"{m.group(1).lower()}={m.group(2)}")),
    ("person", lazy_compile(r"\b(?i:my) (" + _REL + r")(?:,| is called| called| named)? ([A-Z][a-z]+)\b"),
     lambda m: (f"your {m.group(1)} is {m.group(2)}", f"{m.group(1)}={m.group(2)}")),
    ("person", lazy_compile(r"\b([A-Z][a-z]+),? my (" + _REL + r")\b"),
     lambda m: (f"your {m.group(2)} is {m.group(1)}", f"{m.group(2)}={m.group(1)}")),
    ("person", lazy_compile(r"\b([A-Z][a-z]+) (?:is|was) my (" + _REL + r")\b"),
     lambda m: (f"your {m.group(2)} is {m.group(1)}", f"{m.group(2)}={m.group(1)}")),
    #: "I'm learning Spanish", and a note's own "Learning Spanish with
    #: Duolingo." with its "I" dropped (audit 1030 Z59).
    ("learning", lazy_compile(r"(?:\b(?:I'm|I am|started|been|now|currently) |^\s*)learning ([A-Za-z]+(?: [a-z]+)?)(?= on| at| with|" + _STOP[3:], re.I),
     lambda m: (f"you're learning {m.group(1)}", m.group(1))),
)


def notes_of(session) -> list[dict]:  # noqa: ANN001  # a SQLAlchemy session
    """The newest notes, as the composer reads them, for what they say of
    the person ("I live in Perth"): a fact is in whichever note it is in."""
    from tessellate.core.database import Entry, writes
    from tessellate.core.read_scope import scope
    from tessellate.entry import manager

    #: Kept until a note changes (L-general-2206): every composed turn read the newest 400 notes whole, and
    #: four concurrent chats at 1,200 notes made other requests wait seconds. Tuples, so no caller edits the memo.
    key = (scope(session), writes(Entry))
    rows = _NOTES_MEMO.get("rows")
    if _NOTES_MEMO.get("key") != key or rows is None:
        rows = tuple((e.id, e.content or "", e.created_at) for e in manager.list_entries(session, limit=400))
        _NOTES_MEMO.update(key=key, rows=rows)
    return [{"id": i, "content": c, "created_at": made, "category": "", "tags": []} for i, c, made in rows]


_NOTES_MEMO: dict = {}
text_memo.register(_NOTES_MEMO.clear)


def birthday(notes: Iterable[dict], now: datetime) -> str | None:
    """The birthday the notes give ("my birthday is 3 December"), as the ISO
    day `reading` takes for "on my birthday" (OPEN-ledger row 459); a month
    or a year alone is no day, so None."""
    from tessellate.ai import recognise

    for fact in facts(notes):
        if fact.key in ("birthday", "born") and re.search(r"\b\d{1,2}(?:st|nd|rd|th)?\b", fact.value):
            day = recognise.resolve(fact.value, now)
            if day is not None:
                return f"2000-{day.month:02d}-{day.day:02d}"
    return None


def facts(notes: Iterable[dict]) -> list[Fact]:
    """Every first-person fact the notes hold, newest note first, one per
    key and value."""
    out: list[Fact] = []
    seen: set[tuple[str, str]] = set()
    for note in notes:
        for sentence in re.split(SENTENCE_END + r"\s+|\n+", str(note.get("content") or "")):
            out.extend(_read(sentence.strip(), note, seen))
    return out


def _read(sentence: str, note: dict, seen: set) -> list[Fact]:
    found = []
    for key, pattern, say in _READERS:
        for m in pattern.finditer(sentence):
            said, value = say(m)
            if (key, value.lower()) in seen or (key == "person" and m.group(0)[:1].isupper() and m.group(1) in _NOT_NAMES):
                continue
            seen.add((key, value.lower()))
            found.append(Fact(key, said.strip(), value.strip(), note, sentence))
    return found


#: Words that open a sentence and are not a person ("Today, my sister").
_NOT_NAMES = frozenset("Then And But So When Today Yesterday Tomorrow Also Now Visited Called Texted Met".split())

# --- what is asked -----------------------------------------------------------

_ASKS: tuple[tuple[str, re.Pattern], ...] = (
    ("live", lazy_compile(r"^(?:where do i live|where(?:'s| is) (?:my )?home|what (?:city|town|country) do i live in|where am i from)\b")),
    ("work", lazy_compile(r"^(?:what do i do(?: for (?:work|a living|a job|money))?|where do i work|what(?:'s| is) my (?:job|work)|what is my occupation)\s*$")),
    ("birthday", lazy_compile(r"^(?:when(?:'s| is) my (?:birthday|bday)|when was i born|what(?:'s| is) my (?:birthday|birth date|date of birth))\b")),
    ("age", lazy_compile(r"^(?:how old am i|what(?:'s| is) my age|how old will i be)\b")),
    ("favourite", lazy_compile(r"^(?:what(?:'s| is| are) my|do i have a) fav(?:ou?rite)? ([a-z]+(?: [a-z]+)?)\s*$")),
    ("person", lazy_compile(r"^(?:what(?:'s| is) my (" + _REL + r")(?:'s|s)? name|who(?:'s| is) my (" + _REL + r")|"
                          r"what(?:'s| is) my (" + _REL + r") called|what do i call my (" + _REL + r"))\b")),
    ("pets", lazy_compile(r"^(?:do i have (?:a |any )?(?:pets?|dogs?|cats?)|what pets do i have)\b")),
    #: Every learn question one verb stem: "what am I learning", "what have I
    #: been studying", "what do I want to learn" (audit 1030 Z59).
    ("learning", lazy_compile(r"^what (?:\w+ )?(?:am i|have i been|do i want to|i'?m) (?:learn|study)(?:ing)?\b")),
    ("profile", lazy_compile(r"^(?:what do you know about me|do you (?:remember|know) me|tell me about (?:me|myself)|who am i(?=\s*$)|"
                           r"what have i told you about (?:me|myself))\b")),
    ("advice", lazy_compile(r"^(?:what|which) should i (eat|watch|listen to|read|cook)\b")),
)

#: "What should I eat?": the favourite that speaks to it.
_ADVICE = {"eat": "food", "cook": "food", "watch": "film", "listen to": "band", "read": "book"}


def _clean(question: str) -> str:
    from tessellate.ai import question_noise

    #: "wat do u know abt me" read as typed would be no question at all.
    q = question_noise.repair(question_noise.tidy(question or ""))
    q = q.strip().lower().rstrip("?!.")
    q = re.sub(r"\b(?:ur|youre)\b", "your", q)
    q = re.sub(r"\bfav\b", "favourite", re.sub(r"\bfavorite\b", "favourite", q))
    return re.sub(r"\s+", " ", re.sub(r"^(?:so|ok|okay|hey|um|and|but)[, ]+", "", q)).replace("whats", "what's")


def asked(question: str) -> tuple[str, str] | None:
    """(kind, what) when the question asks the notes about the person."""
    q = _clean(question)
    for kind, pattern in _ASKS:
        m = pattern.match(q)
        if m:
            return kind, next((g for g in m.groups() if g), "") if m.groups() else ""
    return None


def answer(question: str, notes: Callable[[], list[dict]] | list[dict], today: date | None = None) -> dict | None:
    """The answer, as the composer's dict (text, grounding rows), or None
    when the question is not about the person. `notes` may be a loader, so
    the notebook is read only for a question that needs it."""
    kind = asked(question)
    if kind is None:
        return _paired(question, notes, today)
    loaded = notes() if callable(notes) else notes
    held = facts(loaded)
    today = today or clock.today()
    if kind[0] == "age" and not any(f.key in ("born", "birthday") for f in held):
        stated = _paired(question, loaded, today)
        if stated:
            return stated
    said = _SAY[kind[0]](kind[1], held, today)
    return _result(*said) if said else None


# --- saying it -------------------------------------------------------------------


def _paired(question: str, notes: Callable[[], list[dict]] | list[dict], today: date | None) -> dict | None:
    """A first-person question the notes answer in one statement (L-chat-748): the sentence, said to the person."""
    from tessellate.ai import personal_pairs

    found = personal_pairs.match(question, notes() if callable(notes) else notes)
    if found is None:
        return None
    sentence, note = found
    fact = Fact("pair", personal_pairs.second_person(sentence.rstrip(".!?")), "", note, sentence)
    line = _line(fact, today or clock.today())
    return _result([line], [_row(fact, line)])


def _day(fact: Fact, today: date) -> str:
    written = _written(fact.note)
    if written is None:
        return ""
    return day_said(written, today)


def _written(note: dict) -> date | None:
    raw = note.get("created_at")
    if isinstance(raw, datetime):
        return raw.date()
    if isinstance(raw, date):
        return raw
    try:
        return datetime.fromisoformat(str(raw).replace(" ", "T")[:19]).date()
    except ValueError:
        return None


def _line(fact: Fact, today: date) -> str:
    day = _day(fact, today)
    text = fact.said[0].upper() + fact.said[1:]
    return f"{text}, going by your note of {day}." if day else f"{text}."


def _row(fact: Fact, line: str) -> dict:
    content = str(fact.note.get("content") or "")
    start = content.find(fact.source)
    row = {"sentence": line, "note_id": fact.note.get("id"), "source": fact.source, "score": 1.0, "digest": True,
           "label": first_line.unmarked(content)[:60]}
    if start >= 0:
        row.update(start=start, end=start + len(fact.source))
    return row


def _one(key: str, missing: str) -> Callable[[str, list[Fact], date], tuple]:
    def say(_what: str, held: list[Fact], today: date) -> tuple:
        found = [f for f in held if f.key == key]
        if not found:
            return [missing], []
        line = _line(found[0], today)
        return [line], [_row(found[0], line)]

    return say


def _age(_what: str, held: list[Fact], today: date) -> tuple:
    born = next((f for f in held if f.key == "born" and re.search(r"\b(19|20)\d\d\b", f.value)), None)
    if born:
        year = int(re.search(r"\b((?:19|20)\d\d)\b", born.value).group(1))
        line = f"You're about {today.year - year}: you were born in {year}, going by your note of {_day(born, today)}."
        return [line], [_row(born, line)]
    birthday = next((f for f in held if f.key == "birthday"), None)
    if birthday:
        line = f"Your notes give your birthday, {birthday.value}, but not the year you were born, so I can't work out your age."
        return [line], [_row(birthday, line)]
    return ["Your notes don't say how old you are or when you were born."], []


def _favourite(what: str, held: list[Fact], today: date) -> tuple:
    what = what.lower().rstrip("s") if what.lower() not in ("glass", "bus") else what.lower()
    favs = [f for f in held if f.key == "favourite"]
    hit = next((f for f in favs if f.value.split("=")[0].rstrip("s") in (what, f"{what}s")), None)
    if hit:
        value = hit.value.split("=", 1)[1]
        line = f"{value[0].upper() + value[1:]}, going by your note of {_day(hit, today)}."
        return [line], [_row(hit, line)]
    if not favs:
        return [f"Your notes don't name a favourite {what}."], []
    others = realise.join_items([f"{f.value.split('=')[0]} ({f.value.split('=', 1)[1]})" for f in favs[:3]])
    return [f"Your notes don't name a favourite {what}. They do name your favourite {others}."], []


def _person(what: str, held: list[Fact], today: date) -> tuple:
    hit = next((f for f in held if f.key == "person" and f.value.lower().startswith(what.lower() + "=")), None)
    if not hit:
        return [f"Your notes don't name your {what}."], []
    name = hit.value.split("=", 1)[1]
    line = f"Your {what} is {name}, going by your note of {_day(hit, today)}."
    return [line], [_row(hit, line)]


def _pets(_what: str, held: list[Fact], today: date) -> tuple:
    pets = [f for f in held if f.key == "person" and f.value.split("=")[0] in _PETS]
    if not pets:
        return ["Your notes don't mention a pet."], []
    lines = [f"Yes: {realise.join_items([f'{p.value.split(chr(61))[1]}, your {p.value.split(chr(61))[0]}' for p in pets])}, going by your notes."]
    return lines, [_row(p, lines[0]) for p in pets]


def _learning(_what: str, held: list[Fact], today: date) -> tuple:
    found = [f for f in held if f.key == "learning"]
    if not found:
        return ["Your notes don't say you're learning anything yet."], []
    line = f"{realise.join_items([f.value for f in found])}, going by your note{'s' if len(found) > 1 else ''} of {_day(found[0], today)}."
    return [line[0].upper() + line[1:]], [_row(f, line[0].upper() + line[1:]) for f in found]


_ORDER = ("live", "work", "birthday", "born", "person", "learning", "favourite")


def _profile(_what: str, held: list[Fact], today: date) -> tuple:
    if not held:
        return ["Only what your notes say, and none of them says anything about you yet. Write a note about yourself and I'll know it."], []
    shown = sorted(held, key=lambda f: _ORDER.index(f.key))[:8]
    lines = [f"From your notes, {realise.count_noun(len(shown), 'thing')} about you:"]
    rows = []
    for f in shown:
        item = f"- {f.said[0].upper() + f.said[1:]}."
        lines.append(item)
        rows.append(_row(f, item[2:]))
    return ["\n".join(lines)], rows


def _advice(what: str, held: list[Fact], today: date) -> tuple | None:
    topic = _ADVICE.get(what, "")
    hit = next((f for f in held if f.key == "favourite" and f.value.split("=")[0].rstrip("s") == topic), None)
    if not hit:
        #: No favourite to go by: the notes may still say ("Next up is Past Lives"), so the search answers.
        return None
    value = hit.value.split("=", 1)[1]
    line = f"Your call, but your favourite {topic} is {value}, going by your note of {_day(hit, today)}."
    return [line], [_row(hit, line)]


_SAY: dict[str, Callable[[str, list[Fact], date], tuple]] = {
    "live": _one("live", "Your notes don't say where you live yet. Write it in a note and I'll know it next time."),
    "work": _one("work", "Your notes don't say what you do for work."),
    "birthday": lambda what, held, today: _one("birthday", "")(what, held, today) if any(f.key == "birthday" for f in held)
    else _one("born", "Your notes don't say when your birthday is.")(what, held, today),
    "age": _age,
    "favourite": _favourite,
    "person": _person,
    "pets": _pets,
    "learning": _learning,
    "profile": _profile,
    "advice": _advice,
}


def _result(lines: list[str], rows: list[dict]) -> dict:
    n = len(rows)
    return {
        "text": "\n\n".join(lines),
        "grounding": rows,
        "next": [],
        "shape": "personal",
        "digest": True,
        "support": {"supported": n, "sentences": n, "unsupported": [], "digest": True},
    }


# --- about the assistant, and the world -------------------------------------------

_SELF: tuple[tuple[re.Pattern, str], ...] = (
    (lazy_compile(r"\b(feelings?|feel things|emotions?|conscious|alive|sentient)\b"),
     "No. I'm a program on this computer that reads your notes; I don't feel things, though I can tell you what you wrote on a hard day."),
    (lazy_compile(r"\b(?:who|what company|which company) (?:made|built|created|wrote|programmed) you\b|\bwho(?:'s| is) your (?:maker|creator|developer)\b"),
     "I'm Atlas, the part of Tessellate that answers from your notes. Tessellate runs on this computer, and no one else sees what you ask."),
    (lazy_compile(r"\bhow old are you\b|\bwhen were you (?:made|born)\b"),
     "Old enough to read your notes, young enough to have no birthday. I'm Atlas, and I live on this computer."),
    #: "are u an ai??", "r u a real person" (INBOX 1485).
    (lazy_compile(r"\b(?:are|r) you (?:even |actually |really |just )?(?:an? )?(?:real |actual )?(?:real|human|person|robot|bot|ai|machine|program|computer|chatbot)\b"),
     "I'm a program, not a person: Atlas, reading your notes on this computer."),
    (lazy_compile(r"\bwhat(?:'s| is) your fav(?:ou?rite)? (\w+)"),
     "I don't have one; I'm a program. I'm happiest when a question finds the right note."),
    (lazy_compile(r"\b(?:keep|tell anyone|share) (?:a |my )?secrets?\b|\bcan i tell you (?:a )?secret\b"),
     "Yes. What you write stays on this computer, and nothing is sent anywhere on its own."),
    (lazy_compile(r"\bdo you (?:sleep|eat|dream|get tired)\b"),
     "No. I'm a program, here whenever you open the app."),
)


#: "am I a good person": not a thing a notebook can say, and not guessed.
_JUDGE = lazy_compile(r"^am i (?:a |an )?(?:good|bad|smart|clever|stupid|dumb|ugly|pretty|attractive|normal|weird|boring|nice|kind|lazy|failure|loser)\b")


def about_me(question: str) -> str | None:
    """A question about the assistant itself, answered in its own voice;
    or one asking it to judge the person, which it does not."""
    q = _clean(question)
    if _JUDGE.match(q):
        return ("That's not something I can judge from a notebook, and I won't guess. "
                "I can find what you wrote about a day, a person or a plan, if that helps.")
    if not re.search(r"\byou(?:r|rself)?\b", q):
        return None
    return next((said for pattern, said in _SELF if pattern.search(q)), None)


_GENERAL = lazy_compile(r"^(?:what|who|where|when|why|how|which)(?:'s| is| are| was| were| did| does| do| many| much| far| long| big)?\b")
#: "what about knitting", "how about sourdough": a topic put forward (the notes
#: are looked in and the thing named), not a question about the world.
_TOPIC_NUDGE = lazy_compile(r"^(?:(?:and|so|hmm+|um+|well|ok(?:ay)?) )*(?:what|how) about\b")
_PERSONAL = lazy_compile(r"\b(?:i|i'm|im|i've|me|my|mine|myself|we|our|us)\b")
#: "the table number", "my booking number": a number only the person's own notes could hold, so a
#: miss is theirs to hear ("None of your notes give ..."), not "general knowledge".
_OWN_NUMBER = lazy_compile(r"\b(?:table|room|seat|booking|reservation|confirmation|reference|flight|ticket|locker|order|account|policy|membership|invoice|tracking)\s+(?:number|no\.?)(?!\w)")
#: "Who is Sam": a bare name is someone the notes may name, not the world's
#: (the engine probe's P1 says "I found nothing about “Sam”").
_WHO_NAME = lazy_compile(r"^who(?:'s| is| was) (?!the |a |an )\w+(?: \w+)?[?.]*$")
#: "where does Sara live": where a named one lives or works is the person's own record, so a miss
#: says no note mentions them, never "general knowledge" (L-chat-993).
_WHERE_NAME = lazy_compile(r"^where (?:does|did|do) (?!the |a |an )(?P<name>\w+(?: \w+)?) (?:live|work|stay|study)\b")


def where_name(question: str) -> str | None:
    """The name in "where does Sara live" (lowered), so a miss names Sara, not "Sara live"."""
    m = _WHERE_NAME.match(_clean(question))
    return m["name"] if m else None


#: "how long until the tax return": a countdown to something the notes may date, so a miss says no note
#: gives the day, never "general knowledge" (the composer's `_until`).
_COUNTDOWN = lazy_compile(r"^how (?:long|many (?:days|weeks|months)) (?:is it |is there |left )?(?:until|till|before)\b")


#: "when did I last feed him", "which is due first", "what's left": a word that points back at the
#: talk or at the person's own deadlines, never a question about the world (L-chat-329).
_POINTS_BACK = lazy_compile(r"\b(?:it|its|that|this|they|them|those|these|he|she|him|her|his|hers|one|ones|due|left)\b")


def points_back(question: str) -> bool:
    """Whether `question` leans on the talk before (a pronoun) or the person's own deadlines."""
    return bool(_POINTS_BACK.search(_clean(question)))


def general(question: str) -> bool:
    """A question about the world, not the person or their notes ("what's
    the capital of France"): with nothing found it is said as such."""
    q = _clean(question)
    if _WHO_NAME.match(q) or _WHERE_NAME.match(q) or _TOPIC_NUDGE.match(q) or _COUNTDOWN.match(q) or _POINTS_BACK.search(q):
        return False
    return bool(_GENERAL.match(q)) and not _PERSONAL.search(q) and not _OWN_NUMBER.search(q) and not re.search(r"\b(?:you|your|note|notes)\b", q)


_OWN_NOTES = lazy_compile(
    r"\b(?:my|our|your)\s+(?:\w+\s+){0,2}(?:notes?|notebook|entries|entry)\b|\b(?:notes?|entry) (?:i|we) (?:ever )?(?:wrote|made|took|saved)\b"
    r"|\bi (?:ever )?(?:wrote|made|saved)\b|\bin (?:my|the) notes\b"
    #: The person's own doings ("what did I do last week", the composer's own
    #: suggested question): their history, which the web cannot know.
    #: A bare "we added" or "my work" is not enough ("what changed in Python
    #: since we added X", "my work visa rules"): the thing done to or the
    #: question's shape has to say it is the person's own record. No date
    #: words here: the recogniser reads those (tests/test_one_reader.py).
    r"|\b(?:notes?|entries|documents?|docs?|boards?|maps?|things?) (?:i|we) (?:did|edited|deleted|created|worked on|added|changed)\b"
    r"|\b(?:what|which|where) (?:did|have) (?:i|we) (?:do|done|make|made|write|written|edit|edited|delete|deleted|create|created|work on|worked on|add|added|change|changed)\b"
    r"|\bmy (?:history|activity)\b|\bmy (?:day|week|month) so far\b"
    #: "How much money have I recorded I've spent": what the person kept a
    #: record of is in the notes, and the web has no copy.
    r"|\bi(?:'ve| have|ve)? (?:recorded|logged|tracked|written down|noted down|jotted down)\b"
)


def about_own_notes(question: str) -> bool:
    """A question about the person's own notes ("the first note I ever
    wrote"): the web has nothing on it, so it is never sent there (INBOX 1345 b)."""
    return bool(_OWN_NOTES.search(_clean(question)))


#: Possessives name the person's own record ("who is my sister", "my wifi
#: password"); "I" names it only with a verb that reports a fact about them
#: ("how much do I owe", "how far did I run", "have I been sleeping"). A bare
#: "how do I install Python" is a how-to the web can answer, so it is not here.
_OWN_RECORD = lazy_compile(
    r"\b(?:my|mine|myself|our|ours)\b"
    r"|\b(?:did|have|had|was|am) (?:i|we)\b"
    r"|\bdo (?:i|we) (?:owe|own|weigh|earn|spend|pay|have)\b"
    r"|\bi(?:'ve| have| had| am|'m| was| spent| owe| paid| weigh| ran| felt| feel| earn| own| got)\b"
)


def about_own_record(question: str) -> bool:
    """A first-person question about the person's own facts: the notes hold
    the answer or nothing does, and the web has no copy. Never sent to a
    search service, and never offered the web tools (audit 1030 A1 to A3)."""
    return bool(_OWN_RECORD.search(_clean(question)))


#: "when is the dentist", "what colour is the bathroom paint": "the", with nothing said of whose or which, is as
#: likely the person's own as the world's, so a miss says what the notes lack (L-chat-2882).
_THE_THING = lazy_compile(
    r"^(?P<ask>when|where|who|(?:what|which) \w+|how \w+)(?P<be>'s| is| are| was| were) (?P<x>the (?!(?:best|worst|most|least|first|last|next)\b)(?!(?:\w+ )*(?:of|in|on|at|for|from|to|with)\b)\w+(?: \w+){0,2})$")


#: "when does Jo's passport expire", "when does my lease end": a thing with an owner is the person's own record, and
#: "the warranty" is as likely theirs as the world's.
_ONES_THING = lazy_compile(r"^(?P<ask>when|where) does (?P<x>(?:\w+'s|my|our|the) \w+(?: (?!(?:run|start|end|go|open|close|finish) )\w+)?) (?P<verb>\w+)(?P<out> out| up| off)?$")


def _does(verb: str) -> str:
    """"expire" as "expires", "finish" as "finishes", "carry" as "carries"."""
    if verb.endswith(("s", "sh", "ch", "x", "z", "o")):
        return f"{verb}es"
    return f"{verb[:-1]}ies" if re.search(r"[^aeiou]y$", verb) else f"{verb}s"


def the_thing(question: str) -> tuple[str, str] | None:
    """("when the dentist is", "the dentist") for "when is the dentist"; None when the question is no such one."""
    asked = _clean(question).rstrip("?.! ")
    if m := _ONES_THING.match(asked):
        thing = re.search(re.escape(m["x"]), question.replace("’", "'"), re.I)
        named = re.sub(r"^(?:my|our)\b", "your", thing[0] if thing else m["x"], flags=re.I)
        return f"{m['ask']} {named} {_does(m['verb'])}{m['out'] or ''}", m["x"]
    m = _THE_THING.match(asked)
    return (f"{m['ask']} {m['x']} {'is' if m['be'] == chr(39) + 's' else m['be'].strip()}", m["x"]) if m else None


def unsaid_reply(question: str, web_on: bool, *, web_pref: bool = False) -> str:
    """The miss for `the_thing`: what the notes do not say, then the web only as the other reading; "" for any other question."""
    found = the_thing(question)
    if not found:
        return ""
    lead = f"Your notes do not say {found[0]}"
    if about_own_record(question):
        return f"{lead}."
    if web_on:
        return f"{lead}, and the web search found nothing to go on."
    if web_pref:
        return f"{lead}. Web search is on, but it runs in Agent mode in Chat, not in Ask."
    return f"{lead}. If you meant it in general, turn on web search in [Settings](#/settings/websearch) to look it up."


#: The weather outside, not a word of a note's ("what did I write about the rain").
_WEATHER_ASKED = re.compile(r"^\W*(?:what(?:'?s| is| will)|how(?:'?s| is|'?ll| will)|will|is|show)\b.*\b(?:weather|forecast|rain|raining|snow|snowing|temperature (?:today|outside|now|tomorrow))\b"
                            r"|^\W*(?:the )?(?:weather|forecast)(?: (?:forecast|today|tonight|tomorrow|now|this \w+|for .+|in .+))*\W*$", re.I)
WEATHER_REPLY = "The weather is not something this app knows by itself. Turn on web search in [Settings](#/settings/websearch) to look it up, or open your phone's weather app."


def general_reply(web_on: bool, *, web_pref: bool = False, by_choice: bool = False) -> str:
    """A question about the world with nothing in the notes. `web_on`: the web
    could run this turn and found nothing. `web_pref`: Settings has web on but
    this mode cannot search (Ask, or Chat without Agent), so the reply names
    the mode, never "turn it on". `by_choice`: the model is up but the person
    chose to answer from notes only (audit 1030 A6, A7)."""
    if web_on:
        return "That's general knowledge rather than something in your notes, and the web search found nothing to go on."
    if web_pref:
        return ("That's general knowledge rather than something in your notes. Web search is on, but it runs in Agent mode in Chat, "
                "not in Ask, so this answer comes from your notes only.")
    if not by_choice:
        return ("That's general knowledge rather than something in your notes. "
                "Turn on web search in [Settings](#/settings/websearch) to look it up.")
    return ("That's general knowledge, and you chose to answer from your notes only, and none of them covers it. "
            "Turn on web search in [Settings](#/settings/websearch) to look it up.")


def asks_the_weather(question: str) -> bool:
    return bool(_WEATHER_ASKED.match(question)) and not must_be_exact(question) and not re.search(r"\b(?:my|notes?|i|we|between|differen\w+|mean\w*|climate|caused?|made of)\b", question, re.I)


#: How a question of health, safety, the law or an office is asked (L-chat-8402): a wrong answer to one does harm.
_YES_NO = r"(?:can|could|should|may|is|are|am|was|will|would|does|do|has|have|if)\b"
_HOW_MUCH = r"(?:how (?:much|many|often|long|soon|old|high|low|far|strong|dangerous|safe|likely|bad)|what(?:'?s| is) (?:the |a )?(?:max\w*|safe\w*|right|correct|recommended|normal|usual)?\s*(?:dos\w+|amount|limit)|at what|what age|when (?:can|should|is)|what happens|what if|what (?:should|can|do|temperature)|which)\b"
_ASKED = re.compile(rf"^(?:so |and |but |ok |hey |hi |please )*(?:{_YES_NO}|{_HOW_MUCH})", re.I)
#: What a wrong yes can hurt: what goes into a body, what is done to one, what burns or poisons, and what the law says.
_HARM = re.compile(
    r"\b(?:eat|eats|eating|drink|drinks|drinking|swallow\w*|feed|ingest\w*|safe|safely|unsafe|dangerous|harmful|poison\w*|toxic|deadly|lethal|fatal|allerg\w*|pregnan\w*|breast ?feed\w*|bab(?:y|ies)|newborns?|infants?|toddlers?"
    r"|dos(?:e|es|age)|overdose|mg|pills?|tablets?|medicines?|medication|meds|drugs?|vaccin\w*|antibiotics?|antihistamines?|antidepressants?|ibuprofen|nurofen|advil|paracetamol|panadol|tylenol|acetaminophen|aspirin|codeine|morphine|melatonin|insulin|steroids?|statins?"
    r"|chok\w*|drinking age|(?:during|having) a fit|infect\w*|contagious|cpr|stitches|concussion|hiccups?|hangover|seizure|vitamins?|supplements?|stroke|heart attack|chest pain|blood pressure|bleach|ammonia|chemicals?|carbon monoxide|asbestos|burns?|bleed\w*|nosebleeds?|stings?|blisters?|wounds?|rash|venom|sleepwalk\w*|fevers?|gas leak|electrocut\w*|mou?ld\w*|raw|undercooked|out of date|expired?|past (?:its|the) (?:use|sell|best)|left out|reheat\w*|refreez\w*"
    r"|legal|legally|illegal|the law|lawful|a crime|allowed to|sue|sued|medical|what age can|how old do (?:you|i) have to be|get married|sleep with|bad for|(?:good|safe|ok|okay) for (?:me|you|us|dogs?|cats?|pets?|rabbits?|children|kids)|unhealthy|bitten|sacked|fired|evict\w*|arrested|prosecuted|jail|prison|rights?(?= (?:to|as)\b)|without a licen[cs]e|under ?age)\b"
    r"|\bgive (?:my |a |an |the )?(?:dog|cat|puppy|kitten|rabbit|hamster|horse|bird|child|kid|son|daughter|\w+ year old)s?\b", re.I)
#: What may be done to a body, or by the law, asked in general: "should i induce vomiting", "can my boss read my emails".
#: Only as such an ask: "when is my doctor's appointment" is the notebook's.
_MAY_IT = re.compile(r"^(?:so |and |but |ok |hey |hi |please )*(?:(?:can|could|should|may) (?:i|you|we|someone|people|a|an|(?:the )?police)\b|(?:is it|would it be) (?:ok|okay|bad|good|normal|fine|healthy|wrong)\b|do (?:i|you|we) (?:need|have)\b|does (?:a|an|the)\b|what age can\b|what happens (?:if|when|to)\b"
                     r"|how (?:long|much|many|often) (?:can|should|do|does) (?:i|you|we|a|an|it)\b|can my (?:boss|employer|landlord|landlady|neighbou?rs?|school|company|manager|work)\b)", re.I)
_OF_A_BODY = re.compile(
    r"\b(?:vomit\w*|throw up|be sick|wee|pee|poo|urine|splinters?|ticks?|peroxide|moles?|vitamins?|supplements?|contact lens\w*|sneez\w*|cough\w*|sore|headaches?|migraines?|flu|virus|swollen|sprain\w*|injur\w*|a and e|a&e|hospital|surgery|laxatives?|(?:donate|give) blood|record\w* (?:a|my|the) [\w ]{2,20} (?:at work|without)|painkillers?|sleeping"
    r"|sleep on (?:my|your) \w+|hold(?:ing)? (?:in )?(?:my|your|a|the)? ?(?:breath|wee|pee|sneeze)|(?:go|live|survive) without (?:food|water|sleep|eating|drinking|sleeping)|cuts?(?! (?:my|the) (?:grass|lawn|hair|hedge))|head injury|tattoos?|vote|fined?|police|id\b|overtime"
    r"|landlord|landlady|boss|employer|redundan\w*|notice period|refund|smack|smok\w*|vap\w*|weed|cannabis|alcohol|drunk|hangover)\b", re.I)
#: Who holds a place now. "who was president when ..." is history, and a card's.
_OFFICE = re.compile(
    r"^(?:so |and |hey )*(?:who(?:'?s| is| are|se)?|(?:what(?:'?s| is) )?the name of|name) (?:the )?(?:(?:current|new|present|\w+'s) )*(?:[\w']+ ){0,2}?"
    r"(?:(?:prime minister|pm|president|vice president|king|queen|monarch|chancellor|premier|pope|archbishop|(?:first|chief) minister|taoiseach|speaker of the house|secretary[- ]general|(?:foreign|home|health|defen[cs]e|education) (?:secretary|minister))\b(?! of (?:the )?(?:jungle|beasts|pop|rock|soul|hearts|spades|clubs|diamonds)\b)"
    r"|(?:mayor|ceo|chief executive|head|leader|governor|manager|captain|champions?) of\b)"
    r"(?!.*\b(?:first|last|when|during|while|in \d{3,4}|before|after|ever|youngest|oldest|longest)\b)", re.I)
_MOST_ALIVE = re.compile(r"^who(?:'?s| is| are)? the (?:\w+ )?(?:richest|wealthiest|oldest|tallest|youngest) (?:living )?(?:person|people|man|woman|billionaire)s? (?:alive|living|in the world|on earth)\b", re.I)
#: "Safe" said of the app itself: "are my notes safe", "is it safe to write that in here".
_OF_THE_APP = re.compile(r"\b(?:notes?|notebook|app|here|backups?|passwords?|web search|data|files?|documents?|boards?|whiteboards?|sync|update|install|import|export|delete|model|ai|you)\b", re.I)
_ONLY_SAFE = re.compile(r"\b(?:safe|safely|unsafe|dangerous|harmful|allowed to)\b", re.I)


def never_the_apps(question: str) -> bool:
    """A question on health, safety or the law, which the app's help must not answer for sharing a word with it: "is it safe
    to eat raw beef" got the privacy page's "Yes"."""
    if not must_be_exact(question):
        return False
    return bool(_HARM.search(_ONLY_SAFE.sub(" ", question))) or of_an_office(question) or not _OF_THE_APP.search(question)


def of_an_office(question: str) -> bool:
    """"who is the president of france": it changes, so nothing built in can name them."""
    return bool(_OFFICE.match(question.strip()) or _MOST_ALIVE.search(question))


def must_be_exact(question: str) -> bool:
    """Whether a wrong answer could hurt: health, safety, medicine, the law, or who holds an office now."""
    asked = question.strip()
    return of_an_office(question) or bool(_ASKED.match(asked) and _HARM.search(asked) or _MAY_IT.match(asked) and _OF_A_BODY.search(asked))
