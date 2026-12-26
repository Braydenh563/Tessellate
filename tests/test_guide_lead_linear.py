"""CodeQL 2296 (PR 230): `_PLACE_LAST` in ai/guide_lead.py backtracked on runs
of tabs (`\\s*\\W*` overlap after a bounded `.{2,40}`). Measured as a growth
ratio, not a wall time: eight times the input must cost well under 64 times
the time a quadratic match would."""

from __future__ import annotations

import time

from tessellate.ai import app_howto, filing_noise, guide_lead


def _cost(n: int) -> float:
    text = "where do my notes go" + "\t" * n + "a"
    best = float("inf")
    for _ in range(3):
        t = time.process_time()
        guide_lead.place_last(text)
        best = min(best, time.process_time() - t)
    return best


def test_place_last_is_linear_on_runs_of_tabs() -> None:
    small, large = _cost(2_000), _cost(16_000)
    assert large < max(small, 1e-4) * 20, (small, large)


def test_place_last_still_reads_its_questions() -> None:
    assert guide_lead.place_last("Where do my notifications go?")
    assert guide_lead.place_last("where is my data stored")
    assert not guide_lead.place_last("where is the tag manager")


def _growth(read, make) -> tuple[float, float]:
    def cost(n: int) -> float:
        best = float("inf")
        for _ in range(3):
            began = time.process_time()
            read(make(n))
            best = min(best, time.process_time() - began)
        return best

    return cost(4_000), cost(32_000)


def test_shares_and_the_end_of_a_question_are_read_in_one_pass() -> None:
    """CodeQL on PR 404: a run of digits before "shares", and of tabs inside a how-to."""
    small, large = _growth(filing_noise._without_shared, lambda n: "0" * n + " x shares the")
    assert large < max(small, 1e-4) * 20, (small, large)
    small, large = _growth(app_howto.asked, lambda n: "how do I export" + "\t" * n + "x")
    assert large < max(small, 1e-4) * 20, (small, large)


def test_the_verb_shares_still_goes_and_the_owned_ones_stay() -> None:
    assert filing_noise._without_shared("Mum shares her recipes") == "Mum   her recipes"
    for kept in ("Sold 200 shares the day before", "3,000.50 shares the", "BHP shares the", "x (5% shares the"):
        assert filing_noise._without_shared(kept) == kept
    assert app_howto.asked("how do I export a note ? ! ") == ("how", "export a note")
