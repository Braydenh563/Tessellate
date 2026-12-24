"""Source text: the next step after a stopped turn is the Guide's wording and the chat's markup (L-chat-517).

The report: "A stopped turn leaves nothing to do next: Stopped before an answer.
offers only Sources; no Regenerate, and the question is not put back in the box.
Fix: Every end state of a turn offers the next action (ask again, edit the question)."
"""

from __future__ import annotations

from pathlib import Path

from tests._app_js import frontend_text
from tessellate.ai import help_topics_core_tail


def _after() -> str:
    return frontend_text("js/chat-turn-after.js")


def test_a_stopped_empty_turn_gets_try_again_and_edit():
    js = _after()
    body = js[js.index("function stoppedNextSteps") :][:900]
    assert '"Try again"' in body and '"Edit the question"' in body
    assert "input.value = question" in body
    assert "stoppedNextSteps(t)" in js


def test_an_empty_turn_gets_no_rewrite_row():
    assert "if (answerRaw) Kit.assistantMessageActions(" in _after()


def test_the_guide_says_so():
    text = Path(help_topics_core_tail.__file__).read_text(encoding="utf-8")
    assert "before a word, Try again" in text


def test_a_stop_before_the_first_word_cites_no_sources():
    js = _after()
    assert "const citesNothing = t.stopped && !answerRaw && !toolEvents.length;" in js
    assert "if (sourcesPanel && !citesNothing) recordsHolder.appendChild(sourcesPanel);" in js
