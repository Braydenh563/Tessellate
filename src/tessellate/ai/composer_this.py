"""A question about the one note attached or open, answered from that note's
own record (INBOX 1461, the owner: "when did I make this note?" with a note
attached got the note quoted, then "Oldest first:" with two unrelated notes).

"This note", "this" and "it" with one note attached mean that note. When it
was written, when it was last changed and how long it is are facts the app
holds for the note, so they are said from its record before any search: no
other note is read for them. What it is about and "summarise this" stay the
digest's (`composer_digest_sentences.about_this`), read from the attachment alone.
"""

from __future__ import annotations

import re
from datetime import date, datetime

from tessellate.core import clock
from tessellate.ai import composer_frame, realise, study
from tessellate.core.calendar_words import day_said

#: A question about the note itself, not a subject in it: the asking words,
#: then "this", "it" or "this note" ("when did I make this note", "when was
#: it last edited", "how long is this").
_THIS = r"(?:this|it|that|the) ?(?:note|one|entry|page)?"
_KINDS: tuple[tuple[str, re.Pattern], ...] = (
    ("edited", re.compile(
        rf"^when (?:did i|was|have i|has) (?:last )?(?:{_THIS} )?(?:last )?(?:edit|edited|change|changed|update|updated|modified|modify)\b"
        rf"(?: {_THIS})?(?: last)?$", re.I)),
    ("made", re.compile(
        rf"^when(?:'s| is) {_THIS}$|^when (?:did i|was|have i) (?:{_THIS} )?(?:make|made|write|written|wrote|create|created|start|started|save|saved|add|added)\b"
        rf"(?: {_THIS})?$|^what (?:day|date) (?:did i|was) (?:{_THIS} )?(?:write|written|make|made)(?: {_THIS})?$|^how old is {_THIS}$", re.I)),
    ("length", re.compile(
        rf"^how (?:long|big) is {_THIS}$|^how many words (?:is|are in|does) {_THIS}(?: have)?$|^what(?:'s| is) the word count(?: of {_THIS})?$", re.I)),
)


NOTHING_ATTACHED = "Which note do you mean? Open it, or attach it to your message, and ask again."
WHICH_ONE = "Which one do you mean? There is nothing earlier here for \"the other one\" to follow. Name the note, or open it, and ask again."

#: "The other one" said cold: no answer before it, no note open or attached (L-chat-1103).
_COLD_OTHER = re.compile(r"^(?:and |what about |how about |so )?the other(?: one| note| thing)?(?: then| please)?\W*$", re.I)


def asks_the_other(question: str) -> bool:
    """Whether the whole question is "the other one" and nothing else."""
    return bool(_COLD_OTHER.match((question or "").strip()))


_OF_THE_OTHER = re.compile(r"\bthe other (?:one|project|trip|note)\b", re.I)
#: A line of a list in an answer, as far as its name: "- Harlow: client portal".
_ITEM = re.compile(r"(?m)^[-*] (?:\[)?(?P<name>[^\W\d_][^:\]\n]{1,40}?)(?:\]\([^)]*\))?(?=:|$)")


def _the_one_left(question: str, names: list[str], later: list[tuple[str, str]]) -> tuple[str, str]:
    since = " ".join(asked for asked, _answer in later).lower()
    picked = [n for n in names if n.lower() in since]
    if not picked and re.search(r"\bfirst\b|\b1st\b", since):
        picked = names[:1]
    left = [n for n in names if n not in picked]
    if picked and len(left) == 1:
        return _OF_THE_OTHER.sub(lambda _m: left[0], question), ""
    said = realise.join_items(left[:-1] + ["or " + left[-1]]) if len(left) > 2 else " or ".join(left)
    return "", f"Which one do you mean: {said}?"


def of_the_other(question: str, turns: list[tuple[str, str]]) -> tuple[str, str]:
    """"Who leads the other one" after a list of two or more, each turn its question and answer: `(rewritten, "")`
    where one of two has been asked about since, `("", which do you mean)` where none has, both "" otherwise. Searched
    as bare words it was answered with any note."""
    if asks_the_other(question) or not _OF_THE_OTHER.search(question or ""):
        return "", ""
    for at in range(len(turns) - 1, -1, -1):
        names = [m["name"].strip() for m in _ITEM.finditer(turns[at][1])]
        if len(names) < 2:
            continue
        return _the_one_left(question, names, turns[at + 1 :])
    return "", ""


def kind(question: str) -> str:
    """"made", "edited" or "length" for a question about the note itself, else ""."""
    asked = " ".join(re.sub(r"[?.!]+", " ", question or "").split()).lower()
    return next((name for name, pattern in _KINDS if pattern.match(asked)), "")


#: "when is it", "when's this note": the note's own date if it holds one, else when it was written (L-chat-982, L-chat-1221).
_WHEN_IT = re.compile(rf"^when(?:'s| is) {_THIS}$", re.I)


def asks_when_it_is(question: str) -> bool:
    """Whether the question is "when is it" about the note itself, not "when did I write it"."""
    return bool(_WHEN_IT.match(" ".join(re.sub(r"[?.!]+", " ", question or "").split())))


#: "Ten days in May", "4 nights Lisbon", "40 minutes": a length the note gives of its own subject.
_LENGTH_SAID = re.compile(rf"\b(?:\d+|{'|'.join(realise.count_word(n) for n in range(1, 13))})[ -](?:minutes?|mins?|hours?|hrs?|days?|nights?|weeks?|months?|years?|km|miles?)\b", re.I)


def names_a_length(content: str) -> bool:
    """Whether a note says how long its own thing is, so "how long is it" after an answer means that."""
    return bool(_LENGTH_SAID.search(content or ""))


def _day(moment: datetime | None, today: date) -> str:
    if moment is None:
        return ""
    day = moment.date()
    near = realise.relative_day(day, today)
    #: "today" and "yesterday" say more than the date; a date says it exactly.
    return near if near in ("today", "yesterday") else f"on {day_said(day, today)}"


def _which(content: str) -> str:
    """The note named the way the person would know it: its heading, or the
    words it starts with."""
    from tessellate.entry import manager_text

    heading = manager_text.extract_title(content)
    if heading:
        return f"“{realise.cut_title(heading, 60)}”"
    return composer_frame.name_of({"content": content})


#: Han, kana and hangul run together with no spaces, so "words" cannot be counted in them (L25).
_CJK = re.compile(r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uac00-\ud7af]")


def _size(content: str) -> tuple[int, str, int]:
    """(how many, the noun, per minute): characters when the note is mostly CJK, else words."""
    text = study.clean(content)
    characters, words = len(_CJK.findall(text)), len(re.findall(r"[\w'’-]+", _CJK.sub(" ", text)))
    return (characters, "character", 400) if characters > words else (words, "word", 230)


def local(now: datetime, *whens: datetime | None) -> list[datetime | None]:
    """Stored UTC times said in the person's time."""
    def one(when):  # noqa: ANN001, ANN202
        if when is None:
            return None
        aware = clock.aware_utc(when)
        return aware.astimezone(now.tzinfo).replace(tzinfo=None) if now.tzinfo else aware.replace(tzinfo=None)

    return [one(w) for w in whens]


def answer(question: str, content: str, created: datetime | None, edited: datetime | None, today: date) -> str | None:
    """The sentence that answers `question` about one note, or None when the
    question is not one of `kind`'s. `edited` is when a person last changed
    it (`Entry.edited_at`, None when never), in the person's own time."""
    asked = kind(question)
    if not asked or not content:
        return None
    which = _which(content)
    made = _day(created, today)
    if asked == "made":
        return f"You wrote it {made}: {which}." if made else None
    if asked == "edited":
        same = created is None or edited is None or abs((edited - created).total_seconds()) < 60
        changed = _day(edited, today)
        if same or not changed:
            return f"You haven't changed it since you wrote it {made}: {which}." if made else None
        return f"You last changed it {changed}, and wrote it {made}."
    count, noun, rate = _size(content)
    minutes = round(count / rate)
    read = "about a minute" if minutes <= 1 else f"about {realise.count_noun(minutes, 'minute')}"
    return f"It is {realise.count_noun(count, noun)}, {read} to read: {which}."


def how_soon(day_iso: str, today: date) -> str | None:
    """"Is it soon": the day the last answer named (ISO), counted from today (L-chat-329)."""
    try:
        day = date.fromisoformat(day_iso[:10])
    except ValueError:
        return None
    gap, said = (day - today).days, realise.day_and_month(day)
    if gap < 0:
        return f"That has passed: {said} was {realise.count_noun(-gap, 'day')} ago."
    if gap == 0:
        return f"Yes, it is today, {said}."
    lead = "Yes, soon" if gap <= 14 else "Not for a while"
    return f"{lead}: {said} is in {realise.count_noun(gap, 'day')}."
