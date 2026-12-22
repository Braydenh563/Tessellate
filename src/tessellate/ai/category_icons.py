"""An icon for a category, chosen from its words with no chat model.

The owner, 2026-12-22: "can they have auto assigned icons that are generated??
or procedurally chosen?" `data/category_icons.json` groups words by the icons
that fit them; a category's name is read against it first, then the bundled
topics its name points to, then what most of its notes are about, and last
(where the search model is loaded) the group nearest in meaning. Every step is
a table or a fixed threshold, so the same notebook gives the same icons.

**No icon is better than a wrong one:** a step that is not sure answers
nothing, and the category keeps its colour dot.

Pure: no database here. `entry/category_icons.py` decides who needs one and
keeps it.
"""

from __future__ import annotations

import json
import re
import unicodedata
from collections import Counter
from collections.abc import Iterable
from functools import lru_cache
from pathlib import Path

from tessellate.ai import taxonomy

_DATA = Path(__file__).parent / "data" / "category_icons.json"
_WORD = re.compile(r"[a-z0-9]+")
#: The longest phrase the table holds, in words.
_PHRASE = 3
#: What notes must agree on before their words choose: this many notes, this
#: share of them on one icon group, and that many times the next group's.
NOTES_LEAST = 3
NOTES_SHARE = 0.5
NOTES_LEAD = 1.5
#: How near in meaning a name must be to a group, and how much nearer than the
#: next unrelated group. Measured with bge-small-en-v1.5 on 50 names the table
#: does not hold (30 with a subject, 20 without): at these, none is wrong.
NEAR_LEAST = 0.67
NEAR_LEAD = 0.05


@lru_cache(maxsize=1)
def _table() -> tuple[tuple[tuple[tuple[str, ...], tuple[str, ...]], ...], frozenset[str]]:
    """The groups as `(icons, words)`, a phrase spaced, and the weak words."""
    raw = json.loads(_DATA.read_text(encoding="utf-8"))
    groups = tuple(
        (tuple(icons.split()), tuple(word.replace("_", " ") for word in words.split()))
        for icons, words in raw["groups"].items()
    )
    return groups, frozenset(raw["weak"].split())


def groups() -> tuple[tuple[tuple[str, ...], tuple[str, ...]], ...]:
    return _table()[0]


@lru_cache(maxsize=1)
def _index() -> dict[str, int]:
    """Word or phrase to its group. The name of a group's best icon counts as
    one of its words, where no line already claims it."""
    index = {word: at for at, (_icons, words) in enumerate(groups()) for word in words}
    for at, (icons, _words) in enumerate(groups()):
        index.setdefault(icons[0].replace("-", " "), at)
    return index


def _tokens(text: str) -> list[str]:
    """Lower-case words with accents folded ("Café" is "cafe")."""
    folded = unicodedata.normalize("NFKD", text or "")
    return _WORD.findall("".join(ch for ch in folded if not unicodedata.combining(ch)).lower())


def _singular(phrase: str) -> str:
    return phrase[:-1] if len(phrase) > 3 and phrase.endswith("s") and not phrase.endswith("ss") else phrase


def _group_of(phrase: str) -> int | None:
    index = _index()
    return index.get(phrase, index.get(_singular(phrase)))


def _word_groups(text: str) -> list[int]:
    """The groups `text` names, the one that decides first: a phrase over its
    words, then the last word that says a subject ("Work travel" is travel),
    then the words that say none ("notes", "ideas", "projects")."""
    words = _tokens(text)
    weak = _table()[1]
    strong, faint, at = [], [], 0
    while at < len(words):
        for size in range(min(_PHRASE, len(words) - at), 0, -1):
            phrase = " ".join(words[at : at + size])
            group = _group_of(phrase)
            if group is not None:
                (faint if phrase in weak else strong).insert(0, group)
                break
        at += size
    return list(dict.fromkeys([*strong, *faint]))


def _topic_groups(weights: dict[str, float]) -> list[int]:
    """The groups the bundled topics name, the heaviest topic first."""
    ordered = sorted(weights, key=lambda topic: (-weights[topic], topic))
    return list(dict.fromkeys(group for topic in ordered for group in _word_groups(topic)))


def _note_groups(notes: list[str]) -> list[int]:
    """What most of the notes are about, or nothing where they disagree."""
    if len(notes) < NOTES_LEAST:
        return []
    votes: Counter[int] = Counter()
    for text in notes:
        votes.update(_topic_groups(taxonomy.topic_weights(text))[:1])
    ranked = sorted(votes.items(), key=lambda item: (-item[1], item[0]))
    if not ranked:
        return []
    first, runner = ranked[0][1], ranked[1][1] if len(ranked) > 1 else 0
    return [ranked[0][0]] if first >= NOTES_SHARE * len(notes) and first >= NOTES_LEAD * runner else []


def _icons_of(found: Iterable[int]) -> list[str]:
    """Each group's icons: every group's best before any group's second."""
    rows = [groups()[at][0] for at in dict.fromkeys(found)]
    deep = max(map(len, rows), default=0)
    return list(dict.fromkeys(f"ph-{row[i]}" for i in range(deep) for row in rows if i < len(row)))


def from_name(name: str) -> list[str]:
    """The icons that fit a category's name, best first; empty when none does."""
    found = _word_groups(name)
    return _icons_of(found[:1] or _topic_groups(taxonomy.name_topics(name))[:1])


def from_notes(notes: list[str]) -> list[str]:
    """The icons that fit what most of a category's notes are about."""
    return _icons_of(_note_groups(notes))


def candidates(name: str, notes: list[str] = ()) -> list[str]:
    """Every icon with a reason, for Pick another: all the name's words, the
    topics it points to, then the notes' subject."""
    return _icons_of([*_word_groups(name), *_topic_groups(taxonomy.name_topics(name)), *_note_groups(list(notes))])


def first_free(icons: list[str], taken: set[str]) -> str | None:
    """The best icon no other category wears, or the best one when all are worn."""
    return next((icon for icon in icons if icon not in taken), icons[0] if icons else None)


def group_phrases() -> list[str]:
    """One phrase a group, for the search model to be near to."""
    return [", ".join(words[:6]) for _icons, words in groups()]


def nearest(scores: Iterable[float]) -> list[str]:
    """The icons of the group nearest in meaning (one cosine a group), when it
    is near enough and clearly nearer than any group it shares no icon with."""
    ranked = sorted(((score, -at) for at, score in enumerate(scores)), reverse=True)
    if not ranked or ranked[0][0] < NEAR_LEAST:
        return []
    best = groups()[-ranked[0][1]][0]
    other = next((score for score, at in ranked[1:] if not set(best) & set(groups()[-at][0])), 0.0)
    return _icons_of([-ranked[0][1]]) if ranked[0][0] - other >= NEAR_LEAD else []
