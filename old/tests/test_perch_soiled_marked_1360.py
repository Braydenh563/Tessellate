"""Source text: the chooser and the scroll look run in a live page (perchwords.js measures them); this pins the marks they rely on.

A perch the sampling found over words is marked as such, so the fit retry cannot take it (L-ui-modernisation-1360).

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
    start = PLACE.index("function nameMarkBuddyWordsMove(")
    return PLACE[start : PLACE.index("\n}\n", start)]


def test_a_scroll_makes_the_beat_look_at_the_words_again() -> None:
    body = _still_good()
    # Once per scroll (the scrollend look is already queued and throttled), not per beat.
    assert "nmbFollow.scrollAt" in body and "nmb.wordsAt" in body
    assert "nameMarkBuddyWordsUnder(nmb.x, nmb.y, nmb.pose, nmb.legs) <= NMB_WORDS_PX" in body
    assert "placeNameMarkBuddy(buddy, false, [nmb.x, nmb.y])" in body
    assert "nameMarkBuddyWordsMove(buddy)" in PLACE[PLACE.index("function nameMarkBuddyCheck(") :]
    assert 'nmb.perch === "yours"' in body, "a place you chose is not moved for words"


def test_every_last_resort_takes_the_fewest_words() -> None:
    tail = SPOTS[SPOTS.index("function nameMarkBuddyChoose") :]
    assert "if (soiled) return soiled;" not in tail, "the covered perch competes on words, it does not win by order"
    assert "smallSoiled" in tail and "nameMarkBuddyFewest(tab, rest)" in tail
    assert "nameMarkBuddyWordsUnder" in SPOTS[SPOTS.index("function nameMarkBuddyFewest(") :][:400]
