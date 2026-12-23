"""L-chat-3243: Regenerate on a skill run, or on a message with a selection, re-sent only the words shown."""

import re

from tests._app_js import frontend_text


def test_the_question_bubble_keeps_the_block_and_the_skill_it_went_with():
    turn = frontend_text("chat-turn.js")
    carried = re.search(r"userBubble\.sent = \{.*", turn).group(0)
    assert "appended: opts.appended" in carried and "...Kit.skillRunOf(opts)" in carried
    #: Only the model's copy gets the block: what was typed stays what is shown.
    helper = frontend_text("chat-turn-stream.js")
    assert "Kit.withAppended(question, base, opts, typed)" in turn
    assert "question + opts.appended" in helper and "question.slice(base.length)" in helper


def test_try_again_on_the_last_answer_does_not_add_the_block_twice():
    edit = frontend_text("chat-edit.js")
    assert "sent?.appended ? again.text : lastChatQuestion" in edit
