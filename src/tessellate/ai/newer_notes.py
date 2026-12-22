""""Since you wrote this": which notes written after a document bear on it, and where.

A document is written once and the notebook keeps going, so a brief or an itinerary goes quietly out of date while
the news sits in notes nobody carries back to it. This finds those notes with no model. A note is offered only when it
shares at least `NEEDED` words with one heading of the page (the page's title counting for every heading) that are
rare in this notebook, so "week" and "talked" connect nothing; under `ENOUGH` of them, names from the page have to make
up the difference (`_enough`). What a note gives to someone else, or says of a dream or last year, is not counted: a
wrong offer costs more than a missed one. Each offer says which words and under which heading, and
quotes the note's own sentence; nothing is written anywhere.

The caller chooses the notes (newer than the page's mark, never private ones) and the corpus rarity is measured in.
"""

from __future__ import annotations

import functools
import hashlib
import json
import math
from collections import Counter
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from datetime import datetime

from tessellate.ai import tag_stem
from tessellate.core.lazyre import lazy_compile
from tessellate.entry import manager_text
from tessellate.search.query import STOPWORDS

#: Rare shared words a note needs before it is offered. One is a coincidence.
NEEDED = 2
#: Shared words that are enough by themselves. Under this, names from the page (its title's words, its proper nouns)
#: have to make up the difference: two shared words that are both names, or three with one. A name and one ordinary
#: word is as often the same person's other business, and silence costs less than that.
ENOUGH = 4
#: A word is rare while it is in at most this share of the notebook (never under `RARE_FLOOR` notes).
RARE_SHARE = 0.08
#: The page's own name (a project, a place) is allowed to be on far more notes and still count.
TITLE_SHARE = 0.25
RARE_FLOOR = 3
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


def _sentences(text: str) -> list[tuple[bool, str]]:
    """(is a heading, sentence) for each sentence of a note, its line marks taken off."""
    out = []
    for line in _prose(text):
        heading = bool(_HEADING.match(line))
        bare = manager_text.wiki_plain(_LEAD.sub("", line.strip())).replace("**", "").strip()
        out.extend((heading, part.strip()) for part in _STOP_AT.split(bare) if part.strip())
    return out


def _quote(text: str, weights: dict[str, float]) -> str:
    """The note's sentence that carries most of what it shares; its body's words before its heading's."""
    best, held = "", (-1, -1, -1.0)
    for heading, sentence in _sentences(text):
        score = sum(weights.get(s, 0.0) for s in _terms(sentence))
        rank = (int(score > 0 and not heading), int(not heading), score)
        if rank > held:
            best, held = sentence, rank
    #: Never cut: the "not" may be past the cut.
    return best if len(best) <= QUOTE_CHARS else ""


def _link_name(text: str) -> str:
    lines = _prose(text)
    own = manager_text.extract_title("\n".join(lines).strip())
    name = own or next((line.strip() for line in lines if line.strip()), "")
    name = name.strip()
    return name if 0 < len(name) <= LINK_CHARS and not any(c in name for c in "[]|#") else ""


def _flat(text: str) -> str:
    return " ".join((text or "").split()).casefold()


def _weights(corpus: Iterable[Note], titled: dict[str, str]) -> Callable[[str], float]:
    """How much a shared word says: nothing once too many notes hold it, more the rarer it is."""
    seen_in: Counter[str] = Counter()
    total = 0
    for other in corpus:
        total += 1
        seen_in.update(_terms(other.text[:NOTE_CHARS]).keys())

    def weight(term: str) -> float:
        share = TITLE_SHARE if term in titled else RARE_SHARE
        if seen_in[term] > max(RARE_FLOOR, int(total * share)):
            return 0.0
        return math.log((total + 1) / (seen_in[term] + 1))

    return weight


def _enough(shared: list[str], heading: dict[str, str] | None, anchors: set[str]) -> bool:
    """Whether the shared words are more than a coincidence. Under a heading (`heading`, its words; None for the page
    as a whole) at least one of them has to be in its own text."""
    if len(shared) < NEEDED or (heading is not None and not any(s in heading for s in shared)):
        return False
    named = len(anchors.intersection(shared))
    return len(shared) >= ENOUGH or named >= 2 or (named == 1 and len(shared) > NEEDED)


def _place(words: dict[str, str], sections: list, titled: dict[str, str], anchors: set[str], weight: Callable[[str], float]) -> tuple[float, str, int, list[str]]:
    """(score, heading, which of that name, shared words) for where a note's words bear hardest; no words when it bears nowhere."""
    best: tuple[float, str, int, list[str]] = (0.0, "", 0, [])
    for name, nth, terms in sections:
        shared = [s for s in words if (s in terms or s in titled) and weight(s) > 0]
        if not _enough(shared, terms if name else None, anchors):
            continue
        score = sum(weight(s) * (1.5 if s in titled else 1.0) for s in shared) + (0.01 if name else 0.0)
        if score > best[0]:
            best = (score, name, nth, shared)
    return best


def find(title: str, content: str, notes: Sequence[Note], corpus: Iterable[Note], limit: int = 8) -> list[Offer]:
    """The notes among `notes` that bear on the page, the closest first."""
    if not notes:
        return []
    titled = _terms(title)
    weight = _weights(corpus, titled)
    sections = [(name, nth, _terms(body)) for name, nth, body in _sections(title, content)]
    linked = {manager_text.wiki_target(inner).casefold() for inner in _WIKI.findall(content or "")}
    page = _flat(content)
    anchors = set(titled) | _names(content)

    mentioned = _terms(f"{title}\n{content}")

    offers: list[Offer] = []
    for note in notes:
        text = note.text[:NOTE_CHARS]
        if any(m.casefold() not in page for m in _ASIDE.findall(text)):
            continue
        words = _own_words(text, mentioned)
        score, section, nth, shared = _place(words, sections, titled, anchors, weight)
        if not shared:
            continue
        link = _link_name(note.text)
        quote = _quote(text, {s: weight(s) for s in shared})
        if not quote or (link and link.casefold() in linked) or _flat(quote.rstrip("…")) in page:
            continue
        offers.append(
            Offer(
                id=note.id,
                title=manager_text.display_title(note.text),
                made=note.made,
                section=section,
                nth=nth,
                shared=[words[s].casefold() for s in sorted(shared, key=lambda s: (-weight(s), s))][:4],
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
