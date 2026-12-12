"""Source text: the Guide musing's contrast and Ask's future-day guard are
CSS and an input handler; measured in the app on 12-12 (opacity 1, the
future day clamped to today with a line), pinned here so they stay.
"""

from __future__ import annotations

import re
from pathlib import Path

from tests._app_js import frontend_text

ROOT = Path(__file__).resolve().parents[1]


def test_the_shown_musing_is_full_strength():
    """Deep audit 1212 ai row 24: 0.85 left the muted line at 3.98:1 in light."""
    css = (ROOT / "frontend/css/01-forms-settings.css").read_text()
    rule = re.search(r"\.progress-musing\.is-shown \{([^}]*)\}", css).group(1)
    assert "opacity: 1;" in rule


def test_a_future_as_of_day_is_today_and_says_so():
    """Deep audit 1212 ai row 26: 2031-01-01 was taken with nothing said."""
    js = frontend_text("gesture-kit.js")
    body = js[js.index("function showAskAsOf(") :]
    body = body[: body.index("\n}\n")]
    assert "box.value > box.max" in body
    assert "has not come yet" in body



def test_help_answers_quote_with_curly_marks_and_keep_their_commas():
    """Deep audit 1212 composer row 35: straight quotes and a run-on in help answers."""
    from tessellate.ai import composer_digest_sentences

    core = (ROOT / "src/tessellate/ai/help_topics_core.py").read_text()
    assert "“probably " in core and "“when I get " in core
    assert "make the text bigger, set text size" in (ROOT / "src/tessellate/ai/help_topics_more.py").read_text()
    assert "“summarise Travel”" in composer_digest_sentences._BASE["nothing_open"]


def test_a_citation_mark_is_never_under_the_smallest_text_step():
    """Deep audit 1212 composer row 36: the mark's font was 8.59 px."""
    css = (ROOT / "frontend/css/02-chat-graph.css").read_text()
    rule = re.search(r"\.answer-citation-link \{([^}]*font-size[^}]*)\}", css).group(1)
    assert "font-size: max(0.7em, var(--text-xs));" in rule
