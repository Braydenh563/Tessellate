"""Source text: the behaviour is front-end script that pytest cannot run without a browser, so these pin the code's text.

LEDGER L752 (owner decided 2026-11-12): the Console keeps its own worker,
and the panel help and the Guide say it runs apart from the page."""
from tessellate.ai.help_topics_more import TOPIC_META as T
from tests._guide import guide


def test_panel_help_says_console_runs_apart():
    assert "in its own worker, apart from any page the file shows" in guide("code-run-panel")


def test_guide_says_console_runs_apart():
    steps = " ".join(T["code-run"]["steps"])
    assert "apart from any page the file shows" in steps
