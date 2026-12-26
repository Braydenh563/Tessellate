"""How positive or negative a piece of text reads (VADER, vendored, MIT; L-chat-394).

The word tables in `composer_compose` (a person's mood), `persona_voices` (a
persona's tone) and `intent` (a remark against a question) each know a few
hundred words. VADER's lexicon holds about 7,500 words and emoji with degree
adverbs, negation and capitals, read from disk with no network call. It is a
fallback behind those tables, used only where they found nothing: the eval in
`tests/test_sentiment.py` (about 70 labelled sentences per task) holds the gain.
"""

from __future__ import annotations

from functools import cache

#: Where "clearly positive" and "clearly negative" begin on VADER's -1 to 1
#: compound score. 0.4 is stricter than the library's own 0.05 on purpose: a
#: fallback should stay quiet on a mild sentence. Fixed before the eval ran.
CLEAR = 0.4


@cache
def _analyzer():  # noqa: ANN202
    """One analyzer: the lexicons (about 550 KB) load on the first read only."""
    from tessellate.vendor.vaderSentiment import SentimentIntensityAnalyzer

    return SentimentIntensityAnalyzer()


def compound(text: str) -> float:
    """-1 (as negative as it gets) to 1 (as positive); 0 for empty text."""
    return float(_analyzer().polarity_scores(str(text or ""))["compound"]) if str(text or "").strip() else 0.0


def band(text: str) -> str:
    """pos, neg or neu: clearly positive, clearly negative, or neither."""
    score = compound(text)
    return "pos" if score >= CLEAR else "neg" if score <= -CLEAR else "neu"



#: The words a remark opens on: the person, the thing at hand, the day, or an
#: exclamation ("I hate Mondays", "today sucks", "wow, that is amazing").
_OPENS = frozenset(
    "i i'm im i've ive i'd i'll me we we're us you you're it it's its this that that's these those today tonight life "
    "everything things feeling feel felt so such wow ugh oh ah aw yay".split()
)
#: "My cat is adorable", "the party was great": an owner and a verb of being make a remark of a noun.
_OWNERS = frozenset("my our the his her their".split())
_BE = frozenset("is are was were been feels felt looks seems sucks".split())
#: A question or an order opens on these: never a mood, whatever its words.
_ASKING = frozenset(
    "what which who whom whose when where why how show find list summarise summarize tell give open search remind "
    "am is are was were do does did can could will would shall should have has had may might must any anything".split()
)


def remark_band(text: str, *, loose: bool = False) -> str:
    """`band`, but only for a sentence shaped like a remark, else neu. A
    question read as a mood is never searched, or is met with "That sounds
    frustrating", and costs more than a remark read as a question
    (L-world-class-930, 931): "did I love the Piranesi book", "quokka
    festival" and "when is the cancer screening" are neutral however VADER
    scores their words.

    Strict (routing): it opens on the person, the thing at hand or an
    exclamation, or on an owner with a verb of being. Loose (a person's mood):
    no question or order shape, and the person or a verb of being somewhere
    in it ("Delighted that the offer came through")."""
    said = str(text or "")
    words = [w for w in (w.strip(".,!;:\"'") for w in said.lower().split()) if w]
    if not words or "?" in said:
        return "neu"
    exclaims = words[:2] in (["what", "a"], ["what", "an"])
    if loose:
        opens = exclaims or (words[0] not in _ASKING and not (_OPENS | _BE).isdisjoint(words))
    else:
        opens = exclaims or words[0] in _OPENS or (words[0] in _OWNERS and not _BE.isdisjoint(words[1:]))
    return band(said) if opens else "neu"
