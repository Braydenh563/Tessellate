"""The owner's 2026-10-10 bugs: "I pressed done and it just didnt give me the
tour at all??" and "says done but the bar is still there??".

Measured 2026-12-05 on a fresh data dir (scratchpad probe, 1440x900): the
welcome's last press ("Start the tour") left the tour card at 336x207 on "1 of
4"; after a reload neither the welcome nor the tour came back. "Mark all as
done" on the first-steps card took the 157px card away, and it stayed away
after a reload. These pin the code paths that do it.
"""

from __future__ import annotations

import re

from tests._app_js import frontend_text


def _fn(text: str, name: str) -> str:
    start = text.index(f"function {name}(")
    return text[start : text.index("\n  }\n", start)]


def test_the_welcome_last_press_opens_the_tour():
    body = _fn(frontend_text("js/onboarding.js"), "onboardingNext")
    assert "closeOnboarding(tourOn)" in body
    assert 'if (tourOn) openTour("basics")' in body


def test_closing_the_welcome_is_remembered():
    body = _fn(frontend_text("js/onboarding.js"), "closeOnboarding")
    assert 'prefs.set("onboardingDone", "1")' in body and 'prefs.set("tourDone", "1")' in body


def test_mark_all_done_removes_the_card_and_remembers_it():
    body = _fn(frontend_text("js/first-run.js"), "getStartedMarkDone")
    assert 'prefs.set("firstStepsHidden", "1")' in body
    assert re.search(r'\$\("dash-first-steps"\)\?\.replaceChildren\(\)', body)
