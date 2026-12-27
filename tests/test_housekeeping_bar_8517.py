"""Start-up housekeeping is not something the person started, so the running bar does not hold the page's foot for it
(L-general-8517: "1 running: Housekeeping" took 52px of a 390 x 780 phone for minutes after every unlock).

The bar draws GET /tasks as it comes, so the server leaves it out (it was a filter in status-bar.js that matched no
row the server sent). Housekeeping the person starts is listed, and so is a start-up run that failed.
"""

from __future__ import annotations

from tessellate.core import jobruns


def test_the_bar_leaves_out_the_start_ups_own_housekeeping_and_nothing_else() -> None:
    assert jobruns.own_start_up({"kind": "job-pass", "origin": "start-up"})
    assert not jobruns.own_start_up({"kind": "job-pass", "origin": "you"})
    assert not jobruns.own_start_up({"kind": "job-pass", "origin": "start-up"}, "failed")
