"""Source text: the behaviour is front-end script that pytest cannot run without a browser, so these pin the code's text.

LEDGER L752 (owner decided 2026-11-12): the Console keeps its own worker,
and the panel help and the Guide say it runs apart from the page."""
from tests._app_js import with_pieces
from tessellate.ai.help_topics_more import TOPIC_META as T


def test_panel_help_says_console_runs_apart():
    src = with_pieces("documents-code.js")
    assert "in its own worker apart from any page the file shows" in src


def test_guide_says_console_runs_apart():
    steps = " ".join(T["code-run"]["steps"])
    assert "apart from any page the file shows" in steps
