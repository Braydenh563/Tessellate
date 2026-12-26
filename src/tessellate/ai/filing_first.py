"""What a note says before any vote: its opening words and its kind (L-general-872, 874).

The words filer weighs every shared word, so a note that opens "Idea: ..." or "Decided to ..."
is outvoted by the nouns after it, and a checklist, a phone line, a spending line or a
journal line is filed by whichever stray word it shares. Two reads come first, both from the
notebook's own categories and notes, no model:

* **the opening**: the first word, or a short "Label:" lead, is a category's name (or its
  singular), or the word at least two of that category's notes open with ("Decided" in Decisions);
* **the kind**, read from the note's shape (checklist, contact, spending line, bill, recipe, link, study meeting, journal
  line, quotation, dated event), filed in the category the notebook keeps for that kind, by name (a link where it keeps that
  site's links), never a new one.

`lexical_filing.decide` calls `read_first` and only files by the vote when it finds nothing.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.ai import filing_errands, filing_noise, plain_words, recognise_units
from tessellate.core.database import Category, Entry, UNCATEGORISED

#: A category is chosen by its opening word only when its notes open with it this often.
MIN_OPENERS = 2
#: The most a "Label:" lead may be.
LEAD_WORDS = 3
LEAD_CONFIDENCE = 85
KIND_CONFIDENCE = 75

_WORD = re.compile(r"[a-z]+")
_LEAD = re.compile(r"^\W*([A-Za-z][A-Za-z' -]{0,40}?)\s*:\s")
#: Spaces and tabs only, each run once: `\s*[-*]?\s*` read a run of tabs two ways (CodeQL, polynomial).
_PHONE = re.compile(r"(?<!\d)\+?\d[\d ()-]{7,}\d(?!\d)")
_MONEY_PAIR = re.compile(r"\b[A-Za-z]{3,}\s+\$?\d+(?:\.\d{2})?\b")
_FEELING = (
    r"(?:i\s+)?(?:felt|feel|feeling|am\s+feeling|was\s+feeling|tired|anxious|exhausted|stressed|"
    r"grateful|proud|happy|sad|bored|worried|flat)\b"
)
_JOURNAL = re.compile(rf"^\W*(?:today\s+)?{_FEELING}", re.I)
_URL = re.compile(r"https?://(?:www\.)?([a-z0-9-]+(?:\.[a-z0-9-]+)+)\S*", re.I)
#: A link with at most this many words beside it is a link note; more, and the words are the note.
LINK_WORDS = 8
_DAY = (
    r"(?:mon|tues?|wed(?:nes)?|thu(?:rs?)?|fri|sat(?:ur)?|sun)(?:day)?|\d{1,2}(?:st|nd|rd|th)?\s+"
    r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*|(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+\d{1,2}"
)
_DATED = re.compile(rf"\b(?:{_DAY})\b", re.I)
_CLOCK = re.compile(r"\b\d{1,2}(?::\d{2})?\s?(?:am|pm)\b|\b\d{1,2}:\d{2}\b", re.I)
#: A dated line (a day or a date and a clock time) of at most this many words is an event; longer, and the words are the note.
EVENT_WORDS = 10
#: A meeting note (a meeting, an agenda) that also names a study setting files with study, not Work (owner 2026-12-21,
#: L-general-1000): a study group or uni meeting, or a group meeting at the library. Read from words the note holds.
_MEETING = re.compile(r"\b(?:meeting|meet|agenda|catch ?up)\b", re.I)
_STUDY_SETTING = re.compile(
    r"\b(?:study group|uni|university|campus|lecture|lectures|tutorial|tutorials|tutor|assignment|assignments|semester|"
    r"classmates?|group project|group assignment)\b",
    re.I,
)
_GROUP_AT_LIBRARY = re.compile(r"\bgroup\b(?=.*\blibrary\b)|\blibrary\b(?=.*\bgroup\b)", re.I | re.S)
_QUOTE = re.compile(r'^\s*["“].{3,}["”]\.?\s*$', re.S)

#: The category names a notebook keeps each kind in, best first. A kind with none of them
#: in the notebook is left to the vote.
HOMES = {
    "checklist": ("tasks", "to do", "todo", "to-do", "lists", "personal", "home"),
    "contact": ("people", "contacts", "friends", "family"),
    "spending": ("money", "finance", "finances", "budget", "expenses", "spending"),
    "bill": ("bills", "money", "finance", "finances", "budget", "expenses"),
    "recipe": ("recipes", "cooking", "food", "baking", "kitchen"),
    "link": ("links", "bookmarks"),
    "journal": ("personal", "journal", "diary", "life", "feelings"),
    "quote": ("quotes", "quotations", "sayings"),
    "event": ("calendar", "events", "appointments", "schedule", "diary"),
    "study meeting": ("courses & study", "study", "courses", "education", "uni", "university", "school", "learning"),
    **filing_errands.HOMES,
}


@dataclass
class First:
    """A category a note's opening or kind names, and the line that says why."""

    name: str
    why: str
    confidence: int


#: The kinds read from how a note opens, first match wins: a shopping list is one with boxes too.
_OPENINGS = (
    ("errand", filing_errands.is_list),
    ("checklist", lambda text: _checkbox_lines(text) >= 2),
    ("quote", _QUOTE.match),
    ("journal", _JOURNAL.match),
)


def kind_of(content: str) -> str | None:
    """The note's kind from its shape, or None."""
    text = content.strip()
    opened = next((kind for kind, reads in _OPENINGS if reads(text)), None)
    if opened:
        return opened
    if len(text.split()) <= 8 and _PHONE.search(text):
        return "contact"
    if recognise_units.kitchen_measures(text) >= 2:
        return "recipe"
    if len(_MONEY_PAIR.findall(text)) >= 3:
        return "spending"
    if recognise_units.says_bill(text):
        return "bill"
    if _is_study_meeting(text):
        return "study meeting"
    if len(text.split()) <= EVENT_WORDS and _DATED.search(text) and _CLOCK.search(text):
        return "event"
    if _URL.search(text) and len(_URL.sub(" ", text).split()) <= LINK_WORDS:
        return "link"
    return filing_errands.kind_of(text)


def _is_study_meeting(text: str) -> bool:
    return bool(_MEETING.search(text) and (_STUDY_SETTING.search(text) or _GROUP_AT_LIBRARY.search(text)))


def _checkbox_lines(text: str) -> int:
    """Lines that open with a box ("[ ]", "[x]", "- [ ]"). Read by string
    methods, not a regex: a leading-space pattern over pasted text backtracks
    on long runs of tabs (CodeQL, polynomial regex)."""
    count = 0
    for line in text.splitlines():
        rest = line.lstrip(" \t")
        if rest[:1] in ("-", "*"):
            rest = rest[1:].lstrip(" \t")
        if rest.startswith(("[ ]", "[x]", "[X]", "[]")):
            count += 1
    return count


def _fold(word: str) -> str:
    word = word.lower()
    return word[:-1] if len(word) > 3 and word.endswith("s") else word


def _lead_words(content: str) -> list[str]:
    """The "Label:" lead's words, else the first word."""
    found = _LEAD.match(content)
    lead = found.group(1) if found and len(found.group(1).split()) <= LEAD_WORDS else ""
    #: "Reading is a town" opens with the place, not with the Reading category.
    return _WORD.findall((lead or filing_noise.without_places(content[:80])[:40]).lower())[: LEAD_WORDS if lead else 1]


def _named_by(words: list[str], names: dict[int, str]) -> str | None:
    """The category whose name is the lead (as a whole, or its singular)."""
    folded = {_fold(w) for w in words}
    for name in names.values():
        own = [_fold(w) for w in _WORD.findall(name.lower())]
        if own and (own == [_fold(" ".join(words))] or (len(own) == 1 and own[0] in folded)):
            return name
    return None


def _kept_in(session: Session, names: dict[int, str], exclude: int | None, has) -> str | None:  # noqa: ANN001
    """The category at least `MIN_OPENERS` of whose notes pass `has(text)`, when no other has as many."""
    rows = session.execute(
        select(Entry.id, Entry.category_id, Entry.content).where(Entry.category_id.in_(list(names)), Entry.is_deleted.is_(False))
    ).all()
    kept = Counter(category_id for entry_id, category_id, text in rows if entry_id != exclude and has(text or ""))
    if not kept:
        return None
    (best, count), *rest = kept.most_common(2)
    return names[best] if count >= MIN_OPENERS and not (rest and rest[0][1] >= count) else None


def _opened_by(session: Session, word: str, names: dict[int, str], exclude: int | None) -> str | None:
    """The category whose notes open with `word`."""
    return _kept_in(session, names, exclude, lambda text: _WORD.findall(text[:40].lower())[:1] == [word])


def _linked_from(session: Session, content: str, names: dict[int, str], exclude: int | None) -> tuple[str, str] | None:
    """`(category, site)` where the notebook keeps its links to the site this link note names."""
    site = _URL.search(content).group(1).lower()
    name = _kept_in(session, names, exclude, lambda text: any(m.group(1).lower() == site for m in _URL.finditer(text)))
    return (name, site) if name else None


def _opens_a_topic(word: str) -> bool:
    """A word a category's notes open with only counts when it is not a plain or everyday one ("The", "Monday")."""
    return len(word) >= 4 and word not in plain_words.PLAIN and word not in plain_words.EVERYDAY


def _home(kind: str, names: dict[int, str]) -> str | None:
    kept = {name.lower(): name for name in names.values()}
    return next((kept[h] for h in HOMES[kind] if h in kept), None)


def _kind_home(kind: str | None, content: str, names: dict[int, str]) -> tuple[str | None, str | None]:
    """`(kind, the category that keeps it)`; a shopping list with boxes, where no category keeps shopping, is
    still a checklist."""
    home = _home(kind, names) if kind else None
    if home is None and kind == "errand" and _checkbox_lines(content) >= 2:
        return "checklist", _home("checklist", names)
    return kind, home


def read_first(session: Session, content: str, exclude_entry_id: int | None = None) -> First | None:
    """The category the note's opening or kind names, or None to vote."""
    names = {i: n for i, n in session.execute(select(Category.id, Category.name)).all() if n != UNCATEGORISED}
    words = _lead_words(content.strip())
    if not words or not names:
        return None
    name = _named_by(words, names) or (_opened_by(session, words[0], names, exclude_entry_id) if _opens_a_topic(words[0]) else None)
    if name:
        return First(name, f"It opens with {words[0].capitalize()}, as your {name} notes do.", LEAD_CONFIDENCE)
    kind = kind_of(content)
    linked = _linked_from(session, content, names, exclude_entry_id) if kind == "link" else None
    if linked:
        return First(linked[0], f"It links to {linked[1]}, as your {linked[0]} notes do.", KIND_CONFIDENCE)
    kind, home = _kind_home(kind, content, names)
    if kind and home:
        return First(home, f"It reads as {'an' if kind[0] in 'aeiou' else 'a'} {kind} note, which you keep in {home}.", KIND_CONFIDENCE)
    return None


def file_first(decision, first: First, held_for: str | None):  # noqa: ANN001, ANN201
    """The vote's `decision` with `first`'s category filed first, or held when `held_for` names a
    sensitive topic (decision 6). Where the words alone would have filed it in another category the number goes
    under the review line, so the card asks: in the filing sets 4 of 9 such filings were wrong, and 2 of the 19 the
    words did not contradict (L-general-3201)."""
    from tessellate.ai import filing_evidence, lexical_hold
    from tessellate.ai.filing_decision import Candidate
    from tessellate.entry import manager

    doubted = decision.filed is not None and decision.filed.name != first.name
    confidence = min(first.confidence, manager.REVIEW_CONFIDENCE - 1) if doubted else first.confidence
    chosen = next((c for c in decision.ranked if c.name == first.name), None) or Candidate(
        name=first.name, score=1.0, words=[], topics={}, notes=0, named=True, evidence=filing_evidence.STRONG
    )
    chosen.said = first.why
    decision.ranked = [chosen, *(c for c in decision.ranked if c is not chosen)]
    decision.filed, decision.confidence, decision.held, decision.unsure = chosen, confidence, False, False
    if held_for:
        decision.filed, decision.held, decision.sensitive = None, True, held_for
    elif lexical_hold.is_unsure(confidence):  # "Ask when unsure" is on: a doubted one waits like any other
        decision.filed, decision.unsure = None, True
    return decision
