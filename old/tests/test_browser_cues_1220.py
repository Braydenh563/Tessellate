"""A request that names a link on "the open page" is about the browser, so the browser's own tools are handed
over: "Follow the sourdough starter link on the open page" got `browser_open` only, with `browser_follow` left out
(real-model browser eval, 2026-12-20; `follow the link` was the only wording the cue knew)."""

from __future__ import annotations

import pytest

from tessellate.ai import toolwords


@pytest.mark.parametrize("question", [
    "Follow the sourdough starter link on the open page",
    "follow the rye bread link",
    "On the page you have open, find where it mentions hydration",
    "Go back to the previous page in the browser",
    "Read the rest of the page that is open in the browser",
])
def test_a_browser_request_is_handed_the_whole_browser(question):
    assert {"browser_read", "browser_follow", "browser_find", "browser_back"} <= set(toolwords.web_tools_for(question))


@pytest.mark.parametrize("question", ["Follow up with Dana about the plan", "Pull up my notes on the open plan office", "Which note links to the budget"])
def test_a_note_question_is_not(question):
    assert "browser_follow" not in toolwords.web_tools_for(question)
