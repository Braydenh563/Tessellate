""""Since you wrote this": which notes written after a document bear on it, and where.

A document is written once and the notebook keeps going, so a brief or an itinerary goes quietly out of date while
the news sits in notes nobody carries back to it. A note is offered on evidence, never on shared words alone:
it links to the page or names its title or a heading, or the stored search vector of the note agrees with a line of
the page (`AGREES`) and they share a name. Without vectors only the first holds: a wrong offer costs more than a
missed one. Each offer quotes a whole paragraph of the note; nothing is written anywhere.

The caller chooses the notes (newer than the page's mark, never private ones) and supplies their vectors.
"""

from __future__ import annotations

import functools
import hashlib
import json
import re
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime

from tessellate.ai import tag_stem
from tessellate.core.lazyre import lazy_compile
from tessellate.entry import manager_text
from tessellate.search.query import STOPWORDS

#: The cosine a note and one line of the page need, for the built-in model (`MODEL`) only. Chosen on half of a made-up
#: notebook as the highest recall with nothing wrong; the other half is `tests/test_newer_notes.py`'s eval.
AGREES = 0.72
MODEL = "BAAI/bge-small-en-v1.5"
#: Lines of a page that are embedded.
PAGE_LINES = 200
#: The characters of a note that are read, and of the sentence quoted from it.
NOTE_CHARS = 4000
QUOTE_CHARS = 220
#: The longest first line that can stand as a `[[link]]`.
LINK_CHARS = 60

#: Words notes are written in rather than about. Rarity handles most of these in a big notebook; a small one needs them
#: named, or "need to talk about next week" joins two pages that have nothing to do with each other.
_PLAIN = frozenset(
    """about after again also another back because before being best better both came come could day days did does
    done down each even ever every few find first from get gets getting give goes going good got great had has have
    here how idea ideas into just keep kept last later like little long look looked looks made make makes many may
    maybe month months more most much must need needs new next not note notes now off old once one only other our out
    over own part put quite read really said same say says see seems should since some something sort still such
    sure take takes talk talked tell than that thing things think thinks thought three through time today
    together told tomorrow too try two under until use used very want wants was way week weeks well went were what
    when where which while who why will with without work would year years yesterday yet you your
    hour hours minute minutes night nights morning evening afternoon tonight people person know knew
    finally finish finished
    january february march april june july august september october november december
    monday tuesday wednesday thursday friday saturday sunday""".split()
)

_WORD = lazy_compile(r"[^\W_]+(?:['’][^\W_]+)?")
_HEADING = lazy_compile(r"^ {0,3}(#{1,6})[ \t]+(\S.*)$")
_LEAD = lazy_compile(r"^(?:[#>]+[ \t]*|[-*+][ \t]+(?:\[[ xX]\][ \t]*)?|\d{1,3}[.)][ \t]+)+")
_STOP_AT = lazy_compile(r"(?<=[.!?])[ \t]+")
#: A line that starts a paragraph of its own; any other line carries on the one above (notes are hard-wrapped).
_OPENS = lazy_compile(r"^\s*(?:[-*+][ \t]|\d{1,3}[.)][ \t]|#{1,6}[ \t]|\|)")
#: A note about a dream, a programme, the people next door or a year ago says the page's words about something else.
_ASIDE = lazy_compile(r"(?i)\b(dream(?:t|ed)?|episode|documentary|tv|neighbou?rs?|last year)\b")
_OWNED = lazy_compile(r"\b([^\W\d_]+)['’]s[ \t]+([^\W_]+)")
_WIKI = lazy_compile(r"\[\[([^\[\]\n]{1,300})\]\]")


@dataclass(frozen=True)
class Note:
    id: int
    text: str
    made: datetime


@dataclass(frozen=True)
class Offer:
    id: int
    title: str
    made: datetime
    #: The heading of the page the words belong under; "" is the page as a whole.
    section: str
    #: Which of the headings so named, from 0.
    nth: int
    shared: list[str]
    quote: str
    #: What `[[…]]` would name the note by; "" when it has no name short enough to link.
    link: str
    score: float
    #: The whole note as it was read, so a later change anywhere in it is seen.
    stamp: str


def _key(word: str) -> str:
    """One key for "review", "reviews" and "reviewed", "launch" and "launches", "feed" and "feeding"."""
    if len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
        word = word[:-2] if word.endswith(("ches", "shes", "xes", "sses")) else word[:-1]
    return tag_stem.stem(word)


@functools.lru_cache(maxsize=65536)  # pure, and every open of a page reads the same words again
def _read(found: str) -> str | None:
    """The key a written word counts under; None for one that says nothing about a subject."""
    word = found.casefold().replace("’", "'").removesuffix("'s").replace("'", "")
    if len(word) < 3 or word.isdigit() or word in STOPWORDS or word in _PLAIN:
        return None
    return _key(word)


def _terms(text: str) -> dict[str, str]:
    """{stem: the word as first written} for the words that could be what a text is about."""
    out: dict[str, str] = {}
    for found in dict.fromkeys(_WORD.findall(text or "")):
        key = _read(found)
        if key is not None:
            out.setdefault(key, found)
    return out


def _prose(text: str) -> list[str]:
    """The lines outside fenced code."""
    out, fenced = [], False
    for line in (text or "").split("\n"):
        if line.lstrip().startswith(("```", "~~~")):
            fenced = not fenced
        elif not fenced:
            out.append(line)
    return out


def _sections(title: str, content: str) -> list[tuple[str, int, str]]:
    """(heading, which one of that name, its own text) down the page; fenced code is not read. The text above any other heading, and a first
    heading that only repeats the title, belong to the page as a whole ("")."""
    out: list[tuple[str, int, list[str]]] = [("", 0, [])]
    named: Counter[str] = Counter()
    for line in _prose(content):
        found = _HEADING.match(line)
        if found:
            name = manager_text.plain_label(found.group(2).rstrip("# \t"), 120)
            key = "" if name.casefold() == (title or "").strip().casefold() else name
            out.append((key, named[key.casefold()], [name]))
            named[key.casefold()] += 1
        else:
            out[-1][2].append(line)
    return [(name, nth, "\n".join(lines)) for name, nth, lines in out]


def _names(content: str) -> set[str]:
    """Keys of the words the page writes as names: a capital inside the word or inside a sentence, or a sentence
    opening on two capitals. Headings are left out, being capitalised anyway."""
    out: set[str] = set()
    for line in _prose(content):
        if _HEADING.match(line):
            continue
        for sentence in _STOP_AT.split(_LEAD.sub("", line.strip())):
            words = _WORD.findall(sentence)
            paired = len(words) > 1 and words[1][0].isupper()
            out.update(_terms(" ".join(w for i, w in enumerate(words) if w != w[:1] + w[1:].lower() or (w[0].isupper() and (i or paired)))))
    return out


def _elsewhere(text: str, page: dict[str, str]) -> set[str]:
    """Keys a note only ever gives to someone the page does not mention: "Dad's allotment" is Dad's."""
    theirs: set[str] = set()
    for found in _OWNED.finditer(text):
        owner = _read(found.group(1))
        if owner and owner not in page:
            theirs.update(_terms(found.group(2)))
    return theirs - _terms(_OWNED.sub(" ", text)).keys()


def _own_words(text: str, page: dict[str, str]) -> dict[str, str]:
    theirs = _elsewhere(text, page)
    return {k: w for k, w in _terms(text).items() if k not in theirs}


def _blocks(text: str) -> list[tuple[bool, str]]:
    """(is a heading, paragraph or list item) down a note, soft-wrapped lines rejoined, fenced code left out. Never
    split at a full stop: an abbreviation's looks like a sentence's end, and half a sentence can say the opposite."""
    out: list[tuple[bool, str]] = []
    open_, quoted, fenced = False, False, False
    for line in (text or "").split("\n"):
        if line.lstrip().startswith(("```", "~~~")):
            fenced, open_ = not fenced, False
            continue
        quote = line.lstrip().startswith(">")
        bare = manager_text.wiki_plain(_LEAD.sub("", line.strip())).replace("**", "").strip()
        if fenced or not bare:
            open_ = False
            continue
        heading = bool(_HEADING.match(line))
        if open_ and quote == quoted and not _OPENS.match(line):
            out[-1] = (False, f"{out[-1][1]} {bare}")
        else:
            out.append((heading, bare))
        open_, quoted = not heading, quote
    return out


def _whole_blocks(text: str) -> list[tuple[bool, str]]:
    """The paragraphs of what is read of a note, less the one the cut runs through."""
    blocks = _blocks(text[:NOTE_CHARS])
    return blocks[:-1] if len(text) > NOTE_CHARS else blocks


def _is_aside(text: str, page: str) -> bool:
    return any(m.casefold() not in page for m in _ASIDE.findall(text))


def _quote(blocks: list[tuple[bool, str]], wanted: set[str], phrase: str) -> str:
    """The paragraph that names the page or carries most of what is shared; the body before a heading. Whole or not
    at all: a cut could drop the "not"."""
    best, held = "", (-1, -1, -1)
    for heading, block in blocks:
        score = len(wanted & _terms(block).keys())
        named = int(bool(phrase) and phrase in _flat(block))
        rank = (int((named or score) and not heading), named, score)
        if rank > held:
            best, held = block, rank
    return best if len(best) <= QUOTE_CHARS else ""


def _link_name(text: str) -> str:
    lines = _prose(text)
    own = manager_text.extract_title("\n".join(lines).strip())
    name = own or next((line.strip() for line in lines if line.strip()), "")
    name = name.strip()
    return name if 0 < len(name) <= LINK_CHARS and not any(c in name for c in "[]|#") else ""


def _flat(text: str) -> str:
    return " ".join((text or "").split()).casefold()


def _phrase(flat: str, name: str) -> str:
    """`name` as the note writes it, when it is two words or more and there in full. One word ("Money", "Method") is
    said about anything."""
    wanted = _flat(name)
    if len(wanted.split()) < 2 or not re.search(rf"(?<!\w){re.escape(wanted)}(?!\w)", flat):
        return ""
    return wanted


def _named(text: str, title: str, sections: list) -> tuple[str, int, str] | None:
    """(heading, which of that name, the words) when the note links to the page or names it or a heading of it."""
    flat = _flat(manager_text.wiki_plain(text))
    for name, nth, _ in sections:
        if name and _phrase(flat, name):
            return name, nth, _flat(name)
    links = {manager_text.wiki_target(inner).casefold() for inner in _WIKI.findall(text)}
    if (title or "").strip().casefold() in links - {""} or _phrase(flat, title):
        return "", 0, _flat(title)
    return None


def page_lines(title: str, content: str) -> list[tuple[str, int, str]]:
    """(heading, which of that name, "title: sentence") for each sentence of the page: what a note is compared with."""
    out = []
    for name, nth, body in _sections(title, content):
        for heading, block in _blocks(body):
            if not heading:
                out.extend((name, nth, f"{title}: {part}") for part in _STOP_AT.split(block) if part.strip())
    return out[:PAGE_LINES]


@dataclass(frozen=True)
class Meaning:
    """The notes' stored vectors, and the embedder for the page's lines (both unit length)."""

    vectors: Mapping[int, object]
    embed: Callable[[str], object]

    def nearest(self, note: int, lines: list[tuple[str, int, str]]) -> tuple[float, str, int]:
        held = self.vectors.get(note)
        best = (0.0, "", 0)
        if held is None:
            return best
        for name, nth, line in lines:
            other = self.embed(line)
            if other is not None and len(other) == len(held):
                cosine = float(held @ other)
                if cosine > best[0]:
                    best = (cosine, name, nth)
        return best


def names_of(title: str, content: str) -> set[str]:
    """Keys of the page's names: its title's words and its proper nouns."""
    return set(_terms(title)) | _names(content)


def shares_a_name(text: str, title: str, content: str) -> bool:
    return not names_of(title, content).isdisjoint(_terms(text[:NOTE_CHARS]))


def _evidence(note: int, text: str, title: str, sections: list, lines: list, meaning: Meaning | None, named_word: bool) -> tuple[float, str, int, str] | None:
    """(how sure, heading, which of that name, the page's name as said) for why a note is offered; None for no reason."""
    named = _named(text, title, sections)
    if named:
        return 1.0, *named
    if meaning is None or not named_word:
        return None
    score, section, nth = meaning.nearest(note, lines)
    return (score, section, nth, "") if score >= AGREES else None


def find(title: str, content: str, notes: Sequence[Note], meaning: Meaning | None = None, limit: int = 8) -> list[Offer]:
    """The notes among `notes` that bear on the page, the surest first."""
    if not notes:
        return []
    sections = _sections(title, content)
    lines = page_lines(title, content) if meaning else []
    linked = {manager_text.wiki_target(inner).casefold() for inner in _WIKI.findall(content or "")}
    page = _flat(content)
    anchors = names_of(title, content)
    mentioned = _terms(f"{title}\n{content}")

    offers: list[Offer] = []
    for note in notes:
        text = note.text[:NOTE_CHARS]
        if _is_aside(text, page):
            continue
        words = _own_words(text, mentioned)
        found = _evidence(note.id, text, title, sections, lines, meaning, not anchors.isdisjoint(words))
        if found is None:
            continue
        score, section, nth, phrase = found
        shared = sorted((s for s in words if s in mentioned), key=lambda s: (s not in anchors, s))
        link = _link_name(note.text)
        quote = _quote(_whole_blocks(note.text), set(shared), phrase)
        if not quote or (link and link.casefold() in linked) or _flat(quote) in page:
            continue
        offers.append(
            Offer(
                id=note.id,
                title=manager_text.display_title(note.text),
                made=note.made,
                section=section,
                nth=nth,
                shared=[words[s].casefold() for s in shared][:4],
                quote=quote,
                link=link,
                score=round(score, 3),
                stamp=hashlib.sha256(note.text.encode("utf-8", "replace")).hexdigest()[:16],
            )
        )
    offers.sort(key=lambda o: (-o.score, -o.made.timestamp(), o.id))
    return offers[:limit]


def moved(state: str, idmap: dict) -> str:
    """A page's mark (`Document.newer_state`) read into another notebook: skipped notes under their new ids."""
    try:
        held = json.loads(state)
        skip = [idmap[i] for i in held.get("skip", []) if i in idmap]
    except (AttributeError, TypeError, ValueError):
        return ""
    return json.dumps({**held, "skip": skip})
