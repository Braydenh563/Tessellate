"""Source text: the frontend has no JS test runner here; a browser sweep shows the behaviour, and this pins the code path that gives it.

INBOX 1848 c: the lag report named `/insights/day` at 6.6 s, read as the
dashboard waiting on the model, but the page paints the engine's lines from a
plain `/insights/day` first and only then asks `?refine=1` (dash-day.js). The
report keeps the query's parameter names (never their values, which can be
note text) so the two requests are told apart."""

from __future__ import annotations

from pathlib import Path

from tests._app_js import app_js_text


def test_a_slow_request_is_named_with_its_parameter_names_not_values() -> None:
    """Source text: the lag reporter runs in the page on a real slow request; this pins how it names one."""
    text = (Path(__file__).resolve().parent.parent / "frontend" / "js" / "lag-watch.js").read_text(encoding="utf-8")
    start = text.index("function lagRequest(e)")
    body = text[start : text.index("function lagObserve", start)]
    assert "searchParams.keys()" in body
    assert ".searchParams.values()" not in body and ".search)" not in body


def test_the_dashboard_paints_the_engine_lines_before_it_asks_for_rewording() -> None:
    """Source text: paint order is seen only in a running page; this pins that the engine lines are drawn before the rewording request."""
    text = app_js_text()
    body = text[text.index("async function renderDayDigest"):]
    assert body.index("box.replaceChildren(...(list.childElementCount ? [list] : []))") < body.index("renderDayDigest(box, quietBox, true)")
