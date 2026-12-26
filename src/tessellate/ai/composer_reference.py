"""The offline reference: what a word means, what a thing is, a country's facts, with no model and no network (L-chat-3671).

Three files made by `scripts/build_reference.py` and shipped with the app: WordNet's senses of about 38,000 words, the
openings of about 12,800 Simple English Wikipedia articles, and Wikidata's country facts. Nothing here is the person's:
every answer that uses it says where it came from (`credit`), so general knowledge never passes for a note.
"""

from __future__ import annotations

import functools
import json
import re
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote

from tessellate.core import shelf

_DATA = Path(__file__).resolve().parents[1] / "data"
_LEADING = re.compile(r"^(?:a|an|the|some|any)\s+", re.I)


_WHOLE = re.compile(r"(?<=[.?])\s+(?=[A-Z\"“(\d])")


def sentences(text: str) -> list[str]:
    return [s.strip() for s in _WHOLE.split(" ".join(text.split())) if s.strip()]


@dataclass(frozen=True)
class Article:
    title: str
    text: str

    @property
    def credit(self) -> str:
        """The source line CC BY-SA asks for, and the reader needs: these words are the encyclopedia's, not a note's."""
        url = f"{_articles().about.get('url', '')}{quote(self.title.replace(' ', '_'))}"
        return f"*General knowledge, not from your notes: [{self.title}]({url}), Simple English Wikipedia, CC BY-SA 4.0.*"


@functools.lru_cache(maxsize=1)
def _words() -> shelf.Shelf:
    return shelf.Shelf(_DATA / "dictionary.shelf")


@functools.lru_cache(maxsize=1)
def _articles() -> shelf.Shelf:
    return shelf.Shelf(_DATA / "reference.shelf")


@functools.lru_cache(maxsize=1)
def countries() -> dict[str, dict]:
    try:
        return json.loads((_DATA / "countries.json").read_text(encoding="utf-8"))["countries"]
    except (OSError, ValueError, KeyError):
        return {}


def _singular(word: str) -> str:
    for end, put in (("ies", "y"), ("oes", "o"), ("sses", "ss"), ("ches", "ch"), ("shes", "sh"), ("xes", "x"), ("ves", "f")):
        if word.endswith(end) and len(word) > len(end) + 2:
            return word[: -len(end)] + put
    return word[:-1] if word.endswith("s") and not word.endswith(("ss", "us", "is")) and len(word) > 3 else word


def _forms(name: str) -> list[str]:
    plain = " ".join(str(name or "").lower().replace("’", "'").split()).strip(" ?.!,\"'")
    said = _LEADING.sub("", plain)
    head, _, last = said.rpartition(" ")
    one = f"{head} {_singular(last)}".strip()
    return list(dict.fromkeys(f for f in (said, plain, one, said.replace("-", " "), said.replace(" ", "-"), f"{said}s", said.replace("'s ", " ")) if f))


def is_word(word: str) -> bool:
    return any(f in _words() or f in _articles() for f in _forms(word))


#: One-letter-off names are mended only when they are long enough to have one near neighbour ("photosynthsis").
_NEAR_LENGTH, _NEAR_SCORE = 6, 88


@functools.lru_cache(maxsize=256)
def near(name: str, articles: bool = True) -> str:
    """The article (or word) a misspelt name was meant to be, or ""."""
    from rapidfuzz import fuzz, process

    said = _forms(name)[0] if _forms(name) else ""
    if len(said) < _NEAR_LENGTH or len(said) > 60:
        return ""
    shelf = _articles() if articles else _words()
    found = process.extractOne(said, [k for k in shelf.places if abs(len(k) - len(said)) < 3 and k[:1] == said[:1]], scorer=fuzz.ratio, score_cutoff=_NEAR_SCORE)
    return found[0] if found else ""


#: Short names people use for an article under a longer title.
_KNOWN_AS = {
    "ww2": "world war ii", "wwii": "world war ii", "second world war": "world war ii", "world war 2": "world war ii", "ww1": "world war i", "wwi": "world war i",
    "first world war": "world war i", "world war 1": "world war i", "usa": "united states", "us": "united states", "america": "united states", "uk": "united kingdom", "britain": "united kingdom",
    "ai": "artificial intelligence", "gdp": "gross domestic product", "evolution by natural selection": "natural selection", "pythagoras theorem": "pythagorean theorem",
    "pythagoras' theorem": "pythagorean theorem", "newtons laws": "newton's laws of motion", "newtons laws of motion": "newton's laws of motion", "heart attack": "myocardial infarction",
    "diabetes": "diabetes mellitus", "rms titanic": "titanic", "relativity": "theory of relativity", "quantum physics": "quantum mechanics", "un": "united nations", "eu": "european union",
}


def article(name: str, mend: bool = True) -> Article | None:
    """The encyclopedia's opening on `name`: its title, its plural, a short name for it, or one letter off."""
    shelf = _articles()
    forms = _forms(name)
    key = next((k for f in forms for k in (f, _KNOWN_AS.get(f, ""), shelf.about.get("also", {}).get(f, "")) if k and k in shelf), "") or (near(forms[0]) if mend and forms and not any(f in _words() for f in forms) else "")
    row = shelf.get(key) if key else None
    return Article(row[0], row[1]) if isinstance(row, list) else None


def senses(word: str) -> tuple[str, list[list]]:
    """(the word as the dictionary has it, its senses), each [part, meaning, example, same words, opposite]."""
    key = next((f for f in _forms(word) if f in _words()), "") or near(word, articles=False)
    rows = _words().get(key) if key else None
    return (key, rows) if isinstance(rows, list) else ("", [])


def country(name: str) -> tuple[str, dict] | None:
    said = _forms(name)
    by_low = {k.lower().removeprefix("the "): k for k in countries()}
    key = next((by_low[k] for f in said for k in (f, _KNOWN_AS.get(f, "")) if k in by_low), "")
    return (key, countries()[key]) if key else None


WORD_CREDIT = "*From the built-in dictionary (WordNet), not your notes.*"
COUNTRY_CREDIT = "*General knowledge, not from your notes: Wikidata, as the app shipped.*"
PEOPLE_CREDIT = "*General knowledge, not from your notes: Wikidata and the UN's World Population Prospects 2024.*"
