"""Find by meaning with no model (L-general-180): the words related to a word.

The owner: "often Ill be trying to find smth or remember smth ... it's just
on the tip of my tounge ... Ill try to search for smth similar or related",
and "isnt there whole libraries and word lists ... use those ... to their
upmost". With no embedding model the cosine is zero, so "jogging" never
found the Running log. This table is built only from the word lists the app
already ships, each reviewed where it lives, and adds no data of its own:

* the composer's synonym groups (`composer_ask.SYNONYM_GROUPS`, which carry
  `composer_tables.EXTRA_SYNONYM_GROUPS` and the verb and noun pairs; all in
  `data/composer_tables.json`):
  "jogging" is "running", "taxes" is "tax";
* the composer's concepts (`composer_tables.CONCEPTS`, the same file): "money" is a note
  that says only "rent" or "budget", and back;
* the study glossary's aliases (`data/study_terms.json`);
* the places the clock answers for (`utilities.PLACE_ZONES`): a region holds
  its countries and cities, "Asia" is "Japan";
* the filing taxonomy (`memorymap_taxonomy.json` with the everyday words):
  a word that is one of a topic's own terms names the topic and its other
  one-word terms ("bedtime" is "sleep", "receipt" is "finance" and
  "expenses"); a word met only inside a topic's phrases names just the topic,
  and only when it is met in three topics or fewer.

* `related_pairs`, a small table kept by hand for the pairs no shipped list
  holds ("dawn" and "sunrise", "registering" and "sign up", L-general-191).

* a general thesaurus (`data/thesaurus.json`, built from WordNet by
  `scripts/build_thesaurus.py`, L-general-682): one-word synonyms of everyday
  words, after every list above, so a curated group always ranks first.
Matching is the caller's: the search engine ORs a word with its related
words in a pass of its own, ranked under the words as typed.
"""

from __future__ import annotations

import re
from functools import lru_cache

#: Most related words one word brings, nearest first: a query word becomes one
#: FTS5 group, and a topic's every term in it would be a page of noise.
MAX_RELATED = 40
#: A word inside this many topics' phrases or fewer names them; above it, the
#: word is too general to say what it is about ("launch", "travel").
PHRASE_TOPICS_MAX = 3
#: A topic's one-word terms join only when it has at most this many: "Sleep"
#: says "bedtime", "insomnia", "melatonin"; a hundred-word topic says nothing.
SIBLINGS_MAX = 40

_NAME_WORD = re.compile(r"[a-z]+")
_TOPIC_STOP = frozenset("and the for with of in on at to".split())


def forms(word: str) -> list[str]:
    """`word` and its bases with an ending off ("jogging" is "jogg", "jog";
    "taxes" is "tax"), so the lists' own inflections meet the typed ones."""
    word = word.lower()
    out = [word]
    if word.endswith("ies") and len(word) > 4:
        out.append(word[:-3] + "y")
    elif word.endswith("es") and len(word) > 4:
        out += [word[:-2], word[:-1]]
    elif word.endswith("s") and not word.endswith("ss") and len(word) > 3:
        out.append(word[:-1])
    for end in ("ing", "ed"):
        if word.endswith(end) and len(word) - len(end) >= 3:
            base = word[: -len(end)]
            out += [base, base + "e"]
            if len(base) > 2 and base[-1] == base[-2]:
                out.append(base[:-1])
    return list(dict.fromkeys(out))


def _single(term: str) -> bool:
    return bool(term) and " " not in term and "-" not in term and "/" not in term


def _groups() -> list[tuple[str, ...]]:
    """The synonym groups, the concepts each as one group with its members,
    and the study glossary's terms with their aliases."""
    import json
    from pathlib import Path

    from tessellate import data
    from tessellate.ai import related_pairs

    # The composer reads the same file (`composer_ask.SYNONYM_GROUPS`, `composer_tables.CONCEPTS`); read here
    # directly, so the data flows to this module and not through the composer.
    sheet = data.table("composer_tables.json")
    groups = [g for key in ("SYNONYM_GROUPS.1", "EXTRA_SYNONYM_GROUPS.1", "EXTRA_SYNONYM_GROUPS.2", "VERB_NOUN_PAIRS.1") for g in sheet[key]]
    out = [tuple(w.lower() for w in group) for group in groups]
    out += [(concept, *members) for concept, members in sheet["CONCEPTS.1"].items()]
    study = json.loads((Path(__file__).parent / "data" / "study_terms.json").read_text(encoding="utf-8"))
    out += [(row["term"].lower(), *(a.lower() for a in row.get("aliases", ()))) for row in study if row.get("aliases")]
    out += list(related_pairs.GROUPS)
    return out


def _places() -> dict[str, set[str]]:
    """Region to its places and each place to its region, from the clock's
    place table and the zone names it points at ("Asia/Tokyo")."""
    from tessellate.ai import utilities

    table: dict[str, set[str]] = {}
    zones = dict(utilities.PLACE_ZONES)
    for cities in utilities.SEVERAL_ZONES.values():
        zones.update({city.lower(): zone for city, zone in cities})
    for place, zone in zones.items():
        region, _, city = zone.lower().partition("/")
        if not city or len(place) < 3:
            continue
        city = city.rsplit("/", 1)[-1].replace("_", " ")
        for name in {place, city}:
            table.setdefault(region, set()).add(name)
            table.setdefault(name, set()).add(region)
    #: The zone database files the Americas under one name.
    table.setdefault("americas", set()).update(table.get("america", set()))
    return table


def _topics() -> tuple[dict[str, set[str]], dict[str, set[str]], dict[str, list[str]], dict[str, list[str]]]:
    """(word to the topics it is a term of, word to the topics whose phrases
    hold it, topic to its name's words, topic to its one-word terms)."""
    from tessellate.ai import taxonomy

    as_term: dict[str, set[str]] = {}
    in_phrase: dict[str, set[str]] = {}
    names: dict[str, list[str]] = {}
    siblings: dict[str, list[str]] = {}
    for topic, terms in taxonomy.taxonomy_map().items():
        names[topic] = [w for w in _NAME_WORD.findall(topic.lower()) if w not in _TOPIC_STOP and len(w) > 2]
        ones = []
        for term in (t.lower() for t in terms):
            if _single(term):
                as_term.setdefault(term, set()).add(topic)
                ones.append(term)
            for word in _NAME_WORD.findall(term):
                if len(word) > 3:
                    in_phrase.setdefault(word, set()).add(topic)
        siblings[topic] = list(dict.fromkeys(ones))
    return as_term, in_phrase, names, siblings


@lru_cache(maxsize=1)
def _table() -> tuple:
    """Built once, at the first word asked about, never at import."""
    by_form: dict[str, list[tuple[str, ...]]] = {}
    exact: dict[str, list[tuple[str, ...]]] = {}
    for group in _groups():
        for member in group:
            exact.setdefault(member, []).append(group)
            for form in forms(member):
                by_form.setdefault(form, []).append(group)
    return by_form, exact, _places(), _topics()


#: Most synonyms the general thesaurus adds for one word.
THESAURUS_PER_WORD = 4


#: The verbs and adverbs a question is built from: their dictionary senses ("know" is live, "much" is lots)
#: would match notes the question never named, so the general list leaves them alone.
_QUESTION_WORDS = frozenset("know save much many have make get see take give find tell say think want need show keep like look put set run go come".split())


def _thesaurus(word: str) -> list[str]:
    from tessellate import data

    if word in _QUESTION_WORDS:
        return []

    words = data.table("thesaurus.json")["words"]
    for form in forms(word):
        if form in words:
            return words[form][:THESAURUS_PER_WORD]
    return []


def _from_topics(word: str, topics: tuple, whole: bool = False) -> list[str]:
    """`whole`: a topic's name of several words is one phrase, not its words ("water sports", never "water")."""
    as_term, in_phrase, split, siblings = topics
    names = {topic: [" ".join(words)] if whole and words else words for topic, words in split.items()}
    named = next((as_term[f] for f in forms(word) if f in as_term), None)
    out: list[str] = []
    #: A term of many topics ("book", "budget") says too little to follow.
    if named and len(named) <= PHRASE_TOPICS_MAX:
        for topic in sorted(named):
            out += names[topic]
            if len(siblings[topic]) <= SIBLINGS_MAX:
                out += siblings[topic]
        return out
    if named:
        return out
    met = next((in_phrase[f] for f in forms(word) if f in in_phrase), set())
    if len(met) <= PHRASE_TOPICS_MAX:
        for topic in sorted(met):
            out += names[topic]
    return out


def related(word: str) -> tuple[str, ...]:
    """The words that name what `word` names, or the thing it belongs to,
    nearest first; never `word` or one of its own forms."""
    return _related(word, True)


def close(word: str) -> tuple[str, ...]:
    """Only the words that name what `word` names (the synonym groups, the
    concepts, the glossary, the places, the hand-kept pairs), never the topic
    it belongs to: "warranty" is the Shopping topic's, not a word for it. What
    a suggestion for a tag or a category reads from, where a loose word offers
    the wrong one."""
    return _related(word, False)


def phrased(word: str) -> tuple[str, ...]:
    """`related`, with a topic's name of several words read whole: what Chat's find
    reads, where "sailing" is no note that says "water" (the Water Sports topic's)."""
    return _related(word, True, True)


@lru_cache(maxsize=4096)
def _related(word: str, topics: bool, whole: bool = False) -> tuple[str, ...]:
    word = word.lower().strip()
    if len(word) < 3 or not word.isalpha():
        return ()
    by_form, exact, places, topic_table = _table()
    own = set(forms(word))
    out: list[str] = []
    met: list[tuple[str, ...]] = []
    for form in forms(word):
        for group in by_form.get(form, ()):
            out += group
            met.append(group)
        out += sorted(places.get(form, ()))
    out += _thesaurus(word)
    if topics:
        out += _from_topics(word, topic_table, whole)
    #: One step on through a member's own ending, never further: "purchase"
    #: is "shopping", whose "shop" is "store" (the till receipt's caption).
    for group in met:
        for member in group:
            for form in forms(member)[1:]:
                for other in exact.get(form, ()):
                    out += other if other not in met else ()
    kept = [w for w in dict.fromkeys(out) if w not in own and not own & set(forms(w))]
    return tuple(kept[:MAX_RELATED])


def names(word: str, own: set[str], wanted) -> bool:  # noqa: ANN001
    """`word` is one of the two words nearest to what a category's name (`own`, its forms) names ("jogging" for Running, L-general-431);
    never a topic's term, and not when the note's other words are a pack topic's ("holiday fund", "standing order" are Money's)."""
    from tessellate.ai import taxonomy

    if any(taxonomy.topic_hits(" ".join(w for w in wanted if w != word)).values()):
        return False
    return any(form in own for near in close(word)[:2] for form in forms(near))


def expand(terms: list[str], *, whole: bool = False) -> list[list[str]]:
    """Each term as itself followed by its related words (`phrased` ones when `whole`)."""
    return [[term, *(phrased(term) if whole else related(term))] for term in terms]
