"""The offline reference: what a word means, what a thing is, a country's facts, with no model and no network (L-chat-8402).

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

from tessellate.ai import variants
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
    if len(said) < _NEAR_LENGTH or len(said) > 60 or said in variants.english():  # a "statin" is no slip for satin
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


#: A line put above an article for whoever took a wrong turn: "For the American sport, see American football."
_SIGNPOST = re.compile(r"^\W*(?:(?:this (?:article|page)|it|this) (?:is|talks|tells)(?: \w+)? about\b|for (?:the |other |a |an |[^.;,]{1,60}[,;]? (?:see|check|go to)\b)[^.]*\b(?:see|check|go to)\b"
                       r"|for [^.;,]{1,60}[,;]? (?:see|check|go to)\b|not to be confused with|if you are looking for|you may be (?:wanting|looking)|[^.]{1,60}\bredirects? (?:here|to)\b|see also\b)", re.I)
_SENTENCE = re.compile(r"(?<=[a-z0-9)\]\"”'][.!?])\s*\)?\s+(?=[A-Z\"“(])")


def without_signposts(text: str) -> str:
    said = _SENTENCE.split(text)
    while len(said) > 1 and _SIGNPOST.match(said[0]):
        said = said[1:]
    return " ".join(said)


def _also(name: str, person: bool) -> str:
    """The article a short name stands for. "newton" is Isaac Newton when a person is asked for; an everyday word
    otherwise has its own meaning: "what is a ford" is a river crossing and no president."""
    title = _articles().about.get("also", {}).get(name, "")
    return title if person or name not in _words() or title.startswith(f"{name} (") else ""


def article(name: str, mend: bool = True, person: bool = False) -> Article | None:
    """The encyclopedia's opening on `name`: its title, its plural, a short name for it, or one letter off."""
    shelf = _articles()
    forms = _forms(name)
    key = next((k for f in forms for k in (f, _KNOWN_AS.get(f, ""), _also(f, person)) if k and k in shelf), "") or (near(forms[0]) if mend and forms and not any(f in _words() for f in forms) else "")
    row = shelf.get(key) if key else None
    return Article(row[0], without_signposts(row[1])) if isinstance(row, list) else None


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


@functools.lru_cache(maxsize=1)
def phrases() -> dict:
    """The phrasebook: everyday phrases, each in every language it holds."""
    return json.loads((Path(__file__).parent / "data" / "general_phrases.json").read_text(encoding="utf-8"))


@functools.lru_cache(maxsize=1)
def _said_abroad() -> dict[str, tuple[str, str]]:
    held, table = phrases(), {}
    for phrase, words in held["phrases"].items():
        for language, word in zip(held["languages"], words):
            for form in re.split(r"\s*[/(,]\s*|\)", word or ""):
                if form.strip():
                    table.setdefault(form.strip(" ?.¿¡").lower(), (language, phrase))
    return table


def foreign(said: str) -> str | None:
    """"what does gracias mean": the phrasebook read from the other side."""
    held = _said_abroad().get(said.strip(" ?.\"'“”").lower())
    return f"“{said[:1].upper()}{said[1:]}” is {held[0]} for **{held[1]}**." if held else None


@functools.lru_cache(maxsize=1)
def _capitals() -> dict[str, str]:
    return {str(city).lower(): str(city) for row in countries().values() for city in [row.get("capital")] if city}


def name_of(said: str) -> str:
    """A place or a person's name with its capitals ("eiffel tower" is "Eiffel Tower"); "" for a common word."""
    if found := country(said):
        return found[0] if len(found[0].split()) == len(said.split()) else ""
    if said in _capitals():
        return _capitals()[said]
    held = article(said, mend=False)
    if held is None or held.title.lower() != said or held.title == said:
        return ""
    words = held.title.split()
    if len(words) > 1:
        return held.title if all(w[0].isupper() for w in words) else ""
    return "" if senses(said)[0] == said or re.search(rf"\b{re.escape(said)}\b", held.text) else held.title
