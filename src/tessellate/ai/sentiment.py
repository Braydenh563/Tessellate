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
