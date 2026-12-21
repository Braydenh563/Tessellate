"""How much a no-model filing can honestly claim (L-general-596).

Confidence used to be the best category's share of the score, so one shared
everyday word ("ask", "due", "booked") that only one or two categories held
filed a note at the 85 cap. It now rests on evidence: a topic, the category's
own name or a taught word is worth `STRONG` points; each shared word that is
not an everyday one (`plain_words.EVERYDAY`) and is mostly the category's own
is worth one. No points, no filing (the note waits with choices); the ceiling
for the points is what the confidence may show. A 50-note owner-shaped run
(`tests/test_filing_common_word.py`): 23 filed, 17 right, 6 wrong (3 at 85)
before; 18 filed, 17 right, 1 wrong (0 at 85) after.
"""

from __future__ import annotations

from tessellate.ai import plain_words

STRONG = 2
MIN_EVIDENCE = 1
CEILING = {1: 65, 2: 75, 3: 85}
#: A shared word counts only when this share of its weight is in the category.
DISTINCT_SHARE = 0.6


#: A topic is a reason only where the note is about it: at least this share of the leading topic's weight.
SUBJECT_SHARE = 0.5


def subject_topics(topics: dict, note_topics: dict) -> dict:
    """`topics` less the stray ones: "dinner" in "Mum's birthday dinner" is a word of Cooking, not Cooking's
    note (its subject is Relationships, which Cooking lacks), so it is no reason to file there."""
    lead = max(note_topics.values(), default=0.0)
    return {topic: phrases for topic, phrases in topics.items() if note_topics.get(topic, 0.0) >= SUBJECT_SHARE * lead}


def evidence(name: str, words: list, topics: dict, named: bool, taught: bool, sums: dict, totals: dict | None = None, proper: frozenset = frozenset()) -> int:  # noqa: PLR0913
    """Independent reasons the note belongs in `name` (see the module text). A shared name of the
    note's (`proper`: "Raj") is a reason only beside another: alone it says who, not what (L-general-873).
    `totals` is the caller's per-note memo of each word's weight over every category, so the sum is
    made once per word, not once per candidate."""
    if totals is None:
        totals = {}
    points = STRONG * (bool(topics) + named + taught)
    names = 0
    for word in words:
        if word in plain_words.EVERYDAY:
            continue
        total = totals.get(word)
        if total is None:
            total = totals[word] = sum(bag.get(word, 0.0) for bag in sums.values())
        if total and sums.get(name, {}).get(word, 0.0) >= DISTINCT_SHARE * total:
            points += 1
            names += word in proper
    return 0 if points and points == names else points


def confidence(points: int, share: float) -> int:
    """Between 50 and the ceiling the evidence supports; `share` is word overlap."""
    return max(50, min(CEILING[min(points, 3)], round(40 + 50 * share)))


def rival_score(ranked: list) -> float:
    """The score the best must lead by: the next category's, but a rival held by everyday words alone
    ("felt") does not hold back a leader a telling word holds (L-general-1001); a leader with no word
    of its own still has to lead them."""
    best = ranked[0]

    def only_everyday(c) -> bool:  # noqa: ANN001
        return bool(c.words) and not (c.topics or c.named or c.lexicon) and all(w in plain_words.EVERYDAY for w in c.words)

    return max((c.score for c in ranked[1:] if not (best.words and only_everyday(c))), default=0.0)
