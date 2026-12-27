"""A message that tells the app something: its facts, and the older note each one changes (L-chat-8502).

"Priya's dinner moved to 21 January and Omar is moving to York instead" is two facts. Each is held against the notes that
name the same thing: a note that says another day, time, price, place or name for it is the one the fact changes, and is
named with what it says now. The yes rewrites those words in it, or keeps the fact as a new note linked to it; a fact
no note holds is a note of its own. No model reads any of it, and nothing is written before the yes (`ai/composer_offers.py`
reads the reply; `plan` works the offer out again from the same words, so no state is kept between the turns).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime

from tessellate.ai import act_steps, composer_smalltalk, promises_read, repair_turn, study
from tessellate.core import task_line
from tessellate.core.calendar_words import MONTH_ALT, WEEKDAYS

INTENTS = frozenset({"told"})
MOST = 4

# --- the facts a message tells ---------------------------------------------------------

_LEAD = re.compile(r"^(?:(?:btw|by the way|oh|ok|okay|so|well|also|and|but|actually|update|fyi|for info|heads up|just so you know|just to say|wait|hang on|hold on|note that|turns out|good news|bad news)\b[\s,:]*)+", re.I)
_VERB = (r"is|are|was|were|isn't|aren't|has|have|had|will|won't|costs|cost(?= [£$€\d])|starts?|started|ends?|ended|opens?|opened|closes?|closed|moved|moves|changed|changes|switched|swapped|"
         r"got|gets|became|left|joined|lives?|works?|needs?|wants?|likes?|loves|hates?|prefers?|goes|takes?|runs?|quit|stopped|sold|bought|booked|cancelled|canceled|broke|finished|passed|said")
#: "Number of work notes", "my paint": a word after one of these is still naming the thing, whatever verb it looks like.
_NOT_YET = "".join(rf"(?<!\b{w})" for w in ("of", "my", "our", "the", "a", "an", "your", "for", "about"))
#: What a fact is about: up to seven words that name a thing, never a pronoun the message leaves open, a question word or an order.
_FACT = re.compile(rf"^(?P<subject>(?:[\w'’&.+-]+ ){{0,6}}?[\w'’&+-]+?)(?:(?P<short>['’]s) (?=now |moving |moved |not |no longer |cancelled |off |on )|{_NOT_YET} (?P<verb>{_VERB})\b)\s*(?P<rest>\S.*)?$", re.I)
_MINE = re.compile(r"^i(?:['’]ve| have|['’]m| am)?(?: just| now| finally)? (?P<verb>switched|swapped|changed|moved|quit|stopped|started|joined|bought|sold|booked|cancelled|gave up|sent|paid|promised|owe|lent|gave|called|phoned|emailed|posted|returned|finished|fixed|repaired|mended|picked up|dropped off|handed in|signed|moving|changing|starting|leaving)\b", re.I)
#: "I finished everything on my list" is held against the list (`composer_checklist`).
_A_LIST = re.compile(r"\b(?:(?:to-?do|check)?lists?|to-?dos)\b", re.I)
_NOT_A_THING = frozenset(
    "i you it this that these those there here he she they we who whom whose what which when where why how whether if can could would should do does did is are was were am has have had will "
    "please let lets remind tell show give list find search open make create add save note write set delete remove move change rename tag pin check compare draw sort help read start stop quiz "
    "wen whn wehn hwen wat waht whta wut hwat wher whre wich whcih hwo hw wy whos whats wheres whens hows "
    "one ones first second third last other latter former thing things everything something nothing anything all none both some any no yes not".split()
)
_COUNTS = frozenset("two three four five six seven eight nine ten".split())
#: "nope i dont need that", "you've got that wrong": said to Atlas, and no fact.
_SPEAKERS = frozenset("i ive im you youve youre dont".split())
#: The app's own things: "the van note is wrong" is about the note, not about the van.
_OWN_THINGS = frozenset("note notes reminder reminders document documents list lists answer answers reply app atlas tag tags category categories chat search page button chart board link links file files".split())
_ARTICLES = frozenset("the a an my our his her their your".split())
_HALVES = re.compile(r"(?:,? and (?:also )?|,? but |; |, )(?=\S)")


#: Verbs that say it all: "the gym closed".
_WHOLE_VERBS = frozenset({"moved", "cancelled", "canceled", "closed", "changed"})


#: "so are you an AI": the verb before its subject asks.
_TURNED = re.compile(r"\s*(?:you|i|we|they|he|she|it|there)\b", re.I)
#: A question with its question word left to the end: "today's date is what exactly".
_ASKED_LAST = re.compile(r"\b(?:what|who|whom|where|when|why|how|which(?: one)?|how (?:much|many|long|far|old))(?: (?:exactly|again|now|then|though|please))*[.!\s]*$", re.I)


def _is_fact(text: str) -> bool:
    if text.endswith("?") or _ASKED_LAST.search(text) or len(text.split()) < 3:
        return False
    if _MINE.match(text):
        return not _A_LIST.search(text)
    found = _FACT.match(text)
    if not found or not (found["rest"] or (found["verb"] or "").lower() in _WHOLE_VERBS):
        return False
    return _names_a_thing(found["subject"]) and not _names_what_is_held(found["rest"] or "")


def _names_what_is_held(rest: str) -> bool:
    """"The longest run of days" and "my work notes" name a thing with the word that looked like a verb; "is it on" asks."""
    held = bool(rest) and set(rest.lower().rstrip(".!").split()) <= _OWN_THINGS
    return held or bool(_TURNED.match(rest) or re.match(r"of\b", rest, re.I))


def _names_a_thing(subject: str) -> bool:
    words = [re.sub(r"['’].*$", "", w.lower()) for w in re.findall(r"[\w'’]+", subject)]
    if words[0] in _NOT_A_THING or set(words[:3]) & _SPEAKERS or set(words) & _OWN_THINGS or "about" in words:
        return False
    named = [w for w in words if w not in _ARTICLES]
    #: "My two runs side by side": how many there are names nothing.
    return bool(set(named) - _COUNTS) and named[0] not in _NOT_A_THING


def _halves(sentence: str) -> list[str]:
    """The sentence cut where a whole second fact begins; "fish and chips is on" is one."""
    for cut in _HALVES.finditer(sentence):
        left, right = sentence[: cut.start()], sentence[cut.end():]
        if _is_fact(left) and _is_fact(_LEAD.sub("", right)):
            return [left, *_halves(_LEAD.sub("", right))]
    return [sentence]


def facts(text: str) -> list[str]:
    """The facts `text` tells, in its own words, or [] when it asks, orders or only talks."""
    said = " ".join((text or "").split())
    if not said or len(said) > 1200 or said.endswith("?") or repair_turn.is_repair(said):
        return []
    found = [half for unit in promises_read.sentences(said) for half in _halves(_LEAD.sub("", unit).strip().rstrip(".!"))]
    return [half for half in found if _is_fact(half)]


def tells(text: str) -> bool:
    """Whether `text` is told, not asked: a fact, or an entry about the day."""
    return bool(facts(text)) or composer_smalltalk.entry(text) is not None


# --- the values a sentence states ------------------------------------------------------

_DAY = "|".join(WEEKDAYS)
_VALUES: tuple[tuple[str, re.Pattern], ...] = tuple((kind, re.compile(p, re.I)) for kind, p in (
    ("money", r"[£$€]\s?\d[\d,]*(?:\.\d+)?"),
    ("time", r"\b\d{1,2}(?:[:.]\d\d)?\s?(?:am|pm)\b|\b\d{1,2}:\d\d\b|\b(?:noon|midday|midnight)\b"),
    ("day", rf"(?:\b(?:{_DAY}),? )?(?:\b\d{{1,2}}(?:st|nd|rd|th)?(?: of)? (?:{MONTH_ALT})\b|\b(?:{MONTH_ALT}) \d{{1,2}}(?:st|nd|rd|th)?\b)(?:,? \d{{4}}\b)?|\b\d{{4}}-\d\d-\d\d\b|\b(?:next )?(?:{_DAY})s?\b|\btomorrow\b"),
    ("number", r"(?<![\w.,£$€-])\d[\d,]*(?:\.\d+)?%?(?![\w-])"),
))


@dataclass(frozen=True)
class _Value:
    kind: str
    text: str
    start: int
    end: int


def _values(text: str) -> list[_Value]:
    """The days, times, prices and numbers `text` states, in order; none read twice."""
    found: list[_Value] = []
    for kind, pattern in _VALUES:
        for m in pattern.finditer(text):
            if not any(m.start() < v.end and v.start < m.end() for v in found):
                found.append(_Value(kind, m.group(0), m.start(), m.end()))
    return sorted(found, key=lambda v: v.start)


# --- the older note a fact changes -----------------------------------------------------

_CHANGES = re.compile(r"\b(?:now|moved|moving|instead|changed|switched|cancell?ed|called off|no longer|any ?more|postponed|closed|sold|finished|gone|broken|fixed)\b|\bis off\b", re.I)
#: "from 14 to 21 January", "York instead of Leeds": the value it leaves is not the new one.
_LEAVES = re.compile(r"\bfrom (?:the )?[^,;]+? (?=to )|,? (?:instead of|rather than|and not|not) [^,;]+", re.I)
_TAIL = re.compile(r"[\s,]+(?:now|instead|already|these days|from now on|after all|too|as well)$", re.I)
#: A day told as it went ("Went to the class on 3 December"): what happened, which no later fact rewrites.
_HAPPENED = re.compile(r"\b(?:went|met|saw|felt|did|came|loved|enjoyed|had a|was lovely|was great|was good)\b", re.I)
_COMMON = frozenset("the a an my our his her their your of for to on at in and is now got new s".split())
_LINK_VERB = re.compile(r"^(?:is|are|was|were)$", re.I)
_PREPOSITIONS = "to|in|at|with|for|into|near|on|from"
_WHERE = re.compile(rf"\b(?P<verb>[a-z]{{3,}}) (?P<prep>{_PREPOSITIONS}) (?P<thing>(?:the |a |an )?[\w'’&-]+(?: (?-i:[A-Z])[\w'’&-]+)*)", re.I)
_CALLED = re.compile(r"^(?:now )?(?:called |named )?(?P<value>\S.*)$", re.I)


@dataclass(frozen=True)
class Change:
    """One fact: the older note it changes (0 for none), what that note says, what it would say, and its text after."""

    fact: str
    note_id: int = 0
    title: str = ""
    was: str = ""
    now: str = ""
    before: str = ""
    after: str = ""

    @property
    def same(self) -> bool:
        return bool(self.note_id) and not self.after

    @property
    def adds(self) -> bool:
        return bool(self.after) and not self.was


def _words(text: str) -> set[str]:
    """The naming words, without a possessive or a plural s."""
    found = (re.sub(r"['’]s$", "", w.lower()) for w in re.findall(r"[\w'’-]+", text))
    return {w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w for w in found if w not in _COMMON}


@dataclass(frozen=True)
class _Said:
    text: str
    subject: frozenset
    verb: str
    rest: str
    values: tuple[_Value, ...]


def _read(fact: str) -> _Said:
    found = _FACT.match(fact)
    subject, verb, rest = (found["subject"], found["verb"] or "is", found["rest"] or "") if found else ("", "", fact)
    rest = _TAIL.sub("", _LEAVES.sub("", rest))
    return _Said(fact, frozenset(_words(subject)), verb.lower(), rest, tuple(_values(rest)))


def _spoken(value: _Value, old: _Value, now: datetime) -> str:
    """The new value written as the note writes the old one: its currency, "Thursdays" for "Tuesdays", a date for a day's name."""
    text = value.text
    if old.kind == "money" and value.kind == "number":
        return old.text[0] + text
    if value.kind != "day" or re.search(r"\d", text):
        return text
    bare = text.lower().removeprefix("next ").rstrip("s") if text.lower() != "tomorrow" else ""
    if bare and old.text.lower().endswith("s") and not re.search(r"\d", old.text):
        return f"{bare.capitalize()}s"
    if not re.search(r"\d", old.text):
        return text[:1].upper() + text[1:]
    from tessellate.ai import recognise

    day = recognise.resolve(text, now)
    return f"{day.strftime('%A')} {day.day} {day.strftime('%B')}" if day else text


def _gone_by(day: str, written: datetime | None, today: date) -> bool:
    from tessellate.ai import recognise

    for year, month, number, _weekday in recognise.date_mentions(day):
        if month is None:
            continue
        since = (written or datetime.combine(today, datetime.min.time())).date()
        try:
            meant = date(year or since.year, month, number)
            meant = meant if year or meant >= since else meant.replace(year=meant.year + 1)
        except ValueError:
            return False
        return meant < today
    return False


def _sentences(content: str) -> list[tuple[int, str]]:
    """(where it starts, the sentence) for each line's sentences."""
    out, at = [], 0
    for line in content.split("\n"):
        inside = 0
        for unit in promises_read.sentences(line):
            start = line.find(unit, inside)
            if start >= 0:
                out.append((at + start, unit))
                inside = start + len(unit)
        at += len(line) + 1
    return out


def _paired(said: _Said, old: list[_Value], written: datetime | None, now: datetime) -> tuple[list[tuple[_Value, str]], list[str]] | None:
    """Each value told beside the one the sentence holds of its kind, and the ones it holds none of; None when it holds
    two of a kind, or a day that has been."""
    pairs: list[tuple[_Value, str]] = []
    extra: list[str] = []
    for value in said.values:
        kinds = ("money", "number") if value.kind == "number" and re.match(r"costs?", said.verb) else (value.kind,)
        there = next((group for kind in kinds if (group := [v for v in old if v.kind == kind])), [])
        if len(there) > 1 or there and value.kind == "day" and _gone_by(there[0].text, written, now.date()):
            return None
        if there:
            pairs.append((there[0], _spoken(value, there[0], now)))
        else:
            extra.append(f"at {value.text}" if value.kind == "time" else value.text)
    return pairs, extra


def _new_values(said: _Said, sentence: str, written: datetime | None, now: datetime) -> tuple[str, str, str] | None:
    """(what it says, what it would say, the sentence after) for the days, times and prices both state; the same thing
    twice when nothing differs."""
    paired = _paired(said, _values(sentence), written, now)
    if not paired or not paired[0]:
        return None
    pairs, extra = paired
    differs = [(v, new) for v, new in pairs if v.text.lower() != new.lower()]
    if not differs and not extra:
        return pairs[0][0].text, pairs[0][0].text, sentence
    if extra:
        last, new = (differs or pairs)[-1]
        differs = [(v, n) for v, n in differs if v is not last] + [(last, " ".join([new, *extra]))]
    after = sentence
    for v, new in sorted(differs, key=lambda d: -d[0].start):
        after = after[: v.start] + new + after[v.end:]
    return " and ".join(v.text for v, _ in differs), " and ".join(new for _, new in differs), after


def _new_place(said: _Said, sentence: str) -> tuple[str, str, str] | None:
    """"moving to York" over "moving to Leeds": the same verb and preposition, another thing after it."""
    new = _WHERE.search(f"{said.verb} {said.rest}")
    if not new or _values(new["thing"]):
        return None
    for old in _WHERE.finditer(sentence):
        if old["verb"].lower()[:3] == new["verb"].lower()[:3] and old["prep"].lower() == new["prep"].lower() and not _values(old["thing"]):
            if old["thing"].lower() == new["thing"].lower():
                return old["thing"], old["thing"], sentence
            return old["thing"], new["thing"], sentence[: old.start("thing")] + new["thing"] + sentence[old.end("thing"):]
    return None


_STATED = re.compile(r"^\W*(?P<subject>[^:=.,]{2,60}?)\s*(?::|=|\bis\b|\bare\b)\s*(?:now |called |named )*(?P<value>\S.*?)[.!]*$", re.I)


def _new_name(said: _Said, sentence: str) -> tuple[str, str, str] | None:
    """"my landlord is now Bea Holt" over "Landlord: Tom Reed": one thing, named differently. Both must be a name or a
    number, so "the boiler is broken" never takes the place of "the boiler is in the loft"."""
    old = _STATED.match(sentence)
    value = _CALLED.match(said.rest)
    if not old or not value or not _LINK_VERB.match(said.verb) or _words(old["subject"]) != said.subject:
        return None
    new = value["value"].strip()
    if not all(re.match(r"[A-Z\d]", v) and len(v.split()) <= 6 for v in (old["value"], new)):
        return None
    if old["value"].lower() == new.lower():
        return old["value"], old["value"], sentence
    return old["value"], new, sentence[: old.start("value")] + new + sentence[old.end("value"):]


def _is_about(said, here, content: str, start: int) -> bool:  # noqa: ANN001
    line = content[content.rfind("\n", 0, start) + 1:].partition("\n")[0]
    return said.subject <= here and not task_line.read(line)


def _against(said: _Said, note, now: datetime) -> tuple[int, Change] | None:  # noqa: ANN001
    """What `said` changes in `note`, with how surely: 2 for a value in its place, 1 for a line to add."""
    content = note.content or ""
    title = study.note_title(content)
    everywhere, about = _words(content), None
    for start, sentence in _sentences(content):
        here = _words(sentence)
        #: "She works at the museum" in a note that names Priya.
        named = said.subject <= here or (said.subject <= everywhere and (said.subject & _words(title) or re.match(r"\W*(?:s?he|they)\b", sentence, re.I)))
        if not named or _HAPPENED.search(sentence):
            continue
        found = _new_name(said, sentence) or _new_values(said, sentence, note.created_at, now) or _new_place(said, sentence)
        if found:
            was, new, after = found
            changed = "" if after == sentence else content[:start] + after + content[start + len(sentence):]
            return 2, Change(said.text, note.id, title, was, new, content, changed)
        #: A line of a to-do list is a job, and news of a thing is not added to the list it is on.
        about = about or _is_about(said, here, content, start)
    if not about or not _CHANGES.search(said.text):
        return None
    line = f"Update, {now.day} {now.strftime('%B')}: {_sentence(said.text)}."
    return 1, Change(said.text, note.id, title, "", "", content, f"{content.rstrip()}\n\n{line}")


def _sentence(fact: str) -> str:
    return fact[:1].upper() + fact[1:]


def _change(session, fact: str, now: datetime) -> Change:  # noqa: ANN001
    """The older note this fact changes, the surest first and then the newest, or the fact alone."""
    from tessellate.repo import chat_pool as chat_pool_repo

    said = _read(fact)
    if said.subject <= _SPEAKERS | {"we"}:  # "I finished the report" is no word on every note with an "I" in it
        return Change(fact)
    rarest = max(said.subject, key=len)
    best: tuple[int, Change] | None = None
    for note in chat_pool_repo.containing_text(session, rarest, 60):
        found = _against(said, note, now)
        if found and (best is None or found[0] > best[0]):
            best = found
    return best[1] if best else Change(fact)


def changes(session, text: str, now: datetime) -> list[Change]:  # noqa: ANN001
    """Each fact `text` tells with the older note it changes. An entry about the day is kept whole: only the facts in it
    that change a note are listed, then the entry itself."""
    told = facts(text)
    if len(told) > MOST:
        return []
    found = [_change(session, fact, now) for fact in told]
    if composer_smalltalk.entry(text):
        found = [c for c in found if c.after]
        return [*found, Change(" ".join(text.split()))] if found else []
    return found


# --- the offer -------------------------------------------------------------------------

UPDATE, ADD, NEW_LINKED = "Update that note", "Add it to that note", "Save a new one linked to it"
ONE = "Save it as one note"
NUMBER = {2: "two", 3: "three", 4: "four"}


def _named(change: Change) -> str:
    title = " ".join(change.title.split())
    short = title if len(title) <= 60 else title[:59].rstrip(" ,;.") + "…"
    return f"Your note [“{short}”](#/notes/{change.note_id})"


def offer(found: list[Change]) -> tuple[str, list[str]]:
    """What Chat says to these facts, and its buttons. The last sentence is the offer `composer_offers` reads."""
    if len(found) == 1:
        one = found[0]
        if one.same:
            return f"{_named(one)} already says {one.was}.", []
        if one.adds:
            return f"{_named(one)} is about this. Add it there, or save this as a new note linked to it?", [ADD, NEW_LINKED]
        return f"{_named(one)} says {one.was}. Update it to {one.now}, or save this as a new note linked to it?", [UPDATE, NEW_LINKED]
    if not any(c.after for c in found):
        many = NUMBER[len(found)]
        return f"That is {many} things to remember. Save them as {many} notes?", [f"Save {many} notes", ONE]
    lines = []
    for c in found:
        if c.same:
            lines.append(f"- {_named(c)} already says {c.was}.")
        elif c.adds:
            lines.append(f"- {_named(c)} is about this: I can add “{c.fact}” to it.")
        elif c.after:
            lines.append(f"- {_named(c)} says {c.was}: I can update it to {c.now}.")
        else:
            lines.append(f"- No note says “{c.fact}”: I can save it as a new one." if len(c.fact) <= 80 else "- What you wrote can be a note of its own.")
    doing = [c for c in found if not c.same]
    both = "Do both" if len(doing) == 2 else "Do it" if len(doing) == 1 else "Do all of them"
    return "\n".join(lines) + f"\n\n{both}?", [both, f"Save them as {NUMBER[len(found)]} new notes"]


_PLACES = {"first": 0, "1st": 0, "second": 1, "2nd": 1, "third": 2, "3rd": 2, "last": -1}


def _picked(found: list[Change], only: str) -> list[Change]:
    """"only the first", "just the Omar one", "not the second": the facts those words pick."""
    if not only:
        return found
    words = _words(only)
    at = {i % len(found) for w, i in _PLACES.items() if w in words}
    if not at:
        at = {i for i, c in enumerate(found) if words & _words(c.fact) - {"one"}}
    if re.search(r"\b(?:not|except|without|but)\b", only, re.I):
        at = set(range(len(found))) - at
    return [c for i, c in enumerate(found) if i in at]


def plan(session, parsed: dict, c: dict) -> dict:  # noqa: ANN001
    """The card for a reply to `offer`: `how` is "update" (the notes changed, new facts kept), "new" (each fact its own
    note, linked to the one it changes) or "one"."""
    from tessellate.core import deps
    from tessellate.core.config import user_now

    text, how = parsed["content"], parsed.get("how") or "update"
    found = _picked(changes(session, text, user_now(deps.get_config()).replace(tzinfo=None)), parsed.get("only") or "")
    #: Only the notes the answer linked: a yes changes no other.
    found = [f for f in found if not f.note_id or f"](#/notes/{f.note_id})" in parsed["offered"]]
    if not found:
        return {"line": "Which one? Say it with a word from it, like “just the first”."}
    if how == "one":
        found = [Change(" ".join(text.split()), note_id=next((f.note_id for f in found if f.note_id), 0))]
    steps: list[dict] = []
    labels: list[str] = []
    for change in found:
        if how == "update" and change.after:
            labels.append(f"Update “{c['clip'](change.title, 40)}”")
            steps.append(act_steps.locked_edit(change.note_id, _held(steps, change), _rewritten(steps, change)))
        elif how != "update" or not change.same:
            labels.append(f"Make a new note “{c['clip'](_sentence(change.fact), 40)}”")
            steps += _kept(change)
    label = "; ".join(labels)
    return {"line": c["confirm"](label), "card": c["card"](label, steps, [], [])}


def _kept(change: Change) -> list[dict]:
    """The steps that keep a fact as a note of its own, linked to the one it changes."""
    made = [{"name": "create_note", "arguments": {"content": _sentence(change.fact)}}]
    if change.note_id:
        made.append({"name": "link_notes", "arguments": {"note_id": act_steps.JUST_MADE, "other_note_id": change.note_id}})
    return made


def _held(steps: list[dict], change: Change) -> str:
    """The text this edit starts from: the note's own, or what an earlier fact in the same message left in it."""
    earlier = next((s["arguments"]["content"] for s in reversed(steps) if s["arguments"].get("note_id") == change.note_id and s["name"] == "edit_note"), None)
    return change.before if earlier is None else earlier


def _rewritten(steps: list[dict], change: Change) -> str:
    held = _held(steps, change)
    if held == change.before:
        return change.after
    if change.adds:
        return held + change.after[len(change.before.rstrip()):]
    return held.replace(change.was, change.now, 1)
