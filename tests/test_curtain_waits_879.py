"""L-world-class-879: the opening curtain lifted on the dashboard's widgets
alone, and in 1 of 16 boots the hero line (one row growing to four) and the
first steps (a card and a dock menu) landed after it, moving the page 0.053 in
view. The curtain now waits for all three."""

from __future__ import annotations

from tests._app_js import frontend_text


def _fn(text: str, name: str) -> str:
    start = text.index(f"function {name}(")
    return text[start : text.index("\n}\n", start)]


def test_the_hero_line_and_the_first_steps_are_held_for_the_curtain():
    js = frontend_text("dashboard.js")
    assert "window.dashHeroDrawn = Promise.allSettled([greeted, renderDashSubmessage(), renderDashGlance()]);" in js  # and the greeting's own read, 2026-12-22
    lazy = _fn(js, "renderFirstStepsLazy")
    #: The dock's second First steps menu went 2026-12-22, so the card is the one late part of the steps.
    assert 'dashLine.steps = lazyScript("/js/first-run.js").then((ok) => ok && renderFirstSteps(host));' in lazy
