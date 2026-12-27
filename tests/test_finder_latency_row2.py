"""Source text: the wait is a constant in search.js's input handler.

Find anything row 2 (UI_MODERNISATION): under 150 ms from the last keystroke
to the results at 96 notes, under 300 ms at 5,000.

Measured 2026-12-05 (`scratchpad/ui-sweeps` probe, data1, 1440): the route
answered in 10 to 14 ms and the list redrew 145 to 157 ms after the last key
(272 ms on the first query), so the 180 ms wait before asking was the whole
cost. At 5,000 notes the route takes 13 to 31 ms (`/search`, the test client,
below). The wait is 90 ms: a typist's keys land about 150 ms apart, so a query
still goes out per pause, not per letter, and `finderState.run` drops a stale
answer.
"""

from __future__ import annotations

import re
from tests._clock import cpu_seconds

import pytest

from tests._app_js import frontend_text

SEARCH_JS = frontend_text("search.js")


@pytest.fixture
def five_thousand(session):
    from tessellate.entry import manager

    for i in range(5000):
        manager.create_entry(session, f"note {i} about topic{i % 50} and thing{i % 7}", tags=[f"t{i % 9}"])
    session.commit()
    return session


def test_the_wait_before_asking_leaves_room_under_150_ms():
    wait = re.search(r"finderState\.timer = setTimeout\(finderSearch, [^;]*\? 0 : (\d+)\)", SEARCH_JS)
    assert wait and int(wait.group(1)) <= 90


def test_the_route_answers_well_inside_the_budget_at_five_thousand(client, five_thousand):
    slowest = 0.0
    for q in ["topic7", "topic7 thing3", "note about", "thing", "topcz"]:
        client.get("/search", params={"q": q, "limit": 30})
        #: Process CPU (the route runs on the test client's worker thread): the work done, not a loaded runner's wait.
        started = cpu_seconds()
        assert client.get("/search", params={"q": q, "limit": 30}).status_code == 200
        slowest = max(slowest, cpu_seconds() - started)
    #: 300 ms less the 90 ms wait and a frame to draw; measured 31 ms.
    assert slowest < 0.15, f"{slowest * 1000:.0f} ms"
