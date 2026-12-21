"""A perch the sampling found over words is marked as such, so the fit retry cannot take it (L-ui-modernisation-1360).

perchwords.js (1093x614, 52 notes): the chooser's retry at the smaller size returned the bar's
standing perch with 1,387 square px of notes text under it as if it were clean, because the
branch that skips a perch the samples found covered (`covers`) kept it as the last resort
without the `words` mark that the retry (`small && !small.words`) and the per-tab pick read.
"""

from __future__ import annotations

from tests._app_js import frontend_text

SPOTS = frontend_text("avatars-spots.js")


def test_covered_perch_carries_a_words_mark() -> None:
    start = SPOTS.index("if (covers) {")
    block = SPOTS[start : SPOTS.index("continue;", start)]
    assert "perch.words" in block, "a perch kept as the last resort over words must carry `words`"


def test_the_retry_still_refuses_a_marked_perch() -> None:
    assert "small && !small.words" in SPOTS


PLACE = frontend_text("avatars-place.js")


def _still_good() -> str:
    start = PLACE.index("function nameMarkBuddyStillGood(")
    return PLACE[start : PLACE.index("\n  }\n", start)]


def test_a_scroll_makes_the_beat_look_at_the_words_again() -> None:
    body = _still_good()
    # Once per scroll (the scrollend look is already queued and throttled), not per beat.
    assert "nmbFollow.scrollAt" in body and "nmb.wordsAt" in body
    assert "nameMarkBuddyWordsUnder(nmb.x, nmb.y, nmb.pose, nmb.legs) > NMB_WORDS_PX" in body
    assert 'nmb.perch !== "yours"' in body, "a place you chose is not moved for words"


def test_a_spot_found_at_the_fitted_size_carries_that_size() -> None:
    """Already at the fitted size the retry is skipped; without `fit` the move grew it back over words (943px, Library card)."""
    kept = next(row for row in SPOTS.splitlines() if "const kept = " in row)
    assert "fit: nmb.scale" in kept and "nmb.fitting" in kept
    assert "if (best && !settling) return kept(best);" in SPOTS


def test_a_resting_cat_with_no_tuck_tries_the_small_size_before_standing_over_words() -> None:
    """Library, 1093x614, 52 notes: no tuck, the card won at full size over 1,080px of words; the same spot is clean at 0.75."""
    assert "return smaller(true) || kept(best);" in SPOTS


def test_a_short_fit_pass_that_finds_nothing_is_retried_at_the_full_budget() -> None:
    """Library, 1093x614, 52 notes: the 80-hit fit pass spent itself on the card's words; the clean edge was found at 180."""
    assert "const small = smaller() || smaller(true);" in SPOTS
