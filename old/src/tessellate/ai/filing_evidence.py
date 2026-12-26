"""How much a no-model filing can honestly claim (L-general-596).

Confidence used to be the best category's share of the score, so one shared
everyday word ("ask", "due", "booked") that only one or two categories held
filed a note at the 85 cap. It now rests on evidence: a topic, the category's
own name or a taught word is worth `STRONG` points; each shared word that is
not an everyday one (`plain_words.EVERYDAY`) and is mostly the category's own
is worth one. Under `MIN_EVIDENCE`, no filing (the note waits with choices); the
ceiling for the points is what the confidence may show. A 50-note owner-shaped run
(`tests/test_filing_common_word.py`): 23 filed, 17 right, 6 wrong (3 at 85)
before; 18 filed, 17 right, 1 wrong (0 at 85) after.

One stray word is not proof (audit 2026-12-22): "port" on a laptop is not Travel, and
"simmer" at the end of a page of orders to an AI is not Cooking. A topic said by a single
word among many (`SOLID_SHARE`) is worth one XX
"""

from __future__ import annotations

from tessellate.ai import filing_noise, plain_words

STRONG = 2
MIN_EVIDENCE = 1
#: How many of a note's words are its opening, where it says what it is about.
OPENING = 5
#: The least a category must score to hold a note on one reason alone.
LONE_SCORE = 0.4
#: A topic one phrase of the note names is a strong reason when that phrase is at least this share of its telling words.
SOLID_SHARE = 0.1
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


def _said_by(topics: dict) -> set[str]:
    """The words of the phrases that name `topics`, folded as a note's words are."""
    return {filing_noise.fold(word) for phrases in topics.values() for phrase in phrases for word in phrase.lower().split()}


def _topic_points(topics: dict, by: set[str], note_words) -> int:  # noqa: ANN001
    """What the note's topics are worth: `STRONG` when two phrases say them, or one of several words ("a night"), or one that is a fair part of the note."""
    if not topics:
        return 0
    telling = {word for word in note_words if word not in plain_words.EVERYDAY}
    phrases = {phrase for said in topics.values() for phrase in said}
    return STRONG if len(phrases) > 1 or " " in next(iter(phrases), "") or len(telling & by) >= SOLID_SHARE * len(telling) else 1


def _is_the_subject(reason, note_words) -> bool:  # noqa: ANN001
    """Whether the note's one reason is in its opening ("Lecture 5 notes") or is a fair part of its words, so it
    is what the note is about and not a word at the end of a page of something else."""
    telling = {word for word in note_words if word not in plain_words.EVERYDAY}
    return len(telling & set(reason)) >= SOLID_SHARE * len(telling) or not set(reason).isdisjoint(list(note_words)[:OPENING])


def evidence(name: str, words: list, topics: dict, named: bool, taught: bool, sums: dict, totals: dict | None = None, proper: frozenset = frozenset(), note_words=()) -> int:  # noqa: PLR0913, ANN001
    """Independent reasons the note belongs in `name` (see the module text). A shared name of the
    note's (`proper`: "Raj") is a reason only beside another: alone it says who, not what (L-general-873).
    `totals` is the caller's per-note memo of each word's weight over every category, so the sum is
    made once per word, not once per candidate."""
    if totals is None:
        totals = {}
    by = _said_by(topics)
    topical = _topic_points(topics, by, note_words)
    points = topical + STRONG * (named + taught)
    names = 0
    own = sums.get(name, {})
    kept = []
    for word in words:
        #: The word that weakly named the topic is that one reason, not a second.
        if word in plain_words.EVERYDAY or (topical < STRONG and word in by):
            continue
        total = totals.get(word)
        if total is None:
            total = totals[word] = sum(bag.get(word, 0.0) for bag in sums.values())
        if total and own.get(word, 0.0) >= DISTINCT_SHARE * total:
            kept.append(word)
            names += word in proper
    points += len(kept)
    lone = points == 1 and not _is_the_subject(kept or by, note_words)
    return 0 if lone or points == names else points


def enough(points: int, score: float) -> bool:
    """Whether the reasons are enough to file on: two, or one behind a high score."""
    return points > MIN_EVIDENCE or (points == MIN_EVIDENCE and score >= LONE_SCORE)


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
