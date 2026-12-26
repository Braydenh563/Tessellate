"""L-chat-3243: Regenerate on a skill run, or on a message with a selection, re-sent only the words shown.

Lost once in a merge, with only the source read: these run what is kept and what is read back, in Node.
"""

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="needs Node")

SELECTION = "\n\nThe selected text."


def _asked_again(opts: dict, whole: str, edited: str | None = None) -> list:
    """What goes out when a question that went out with `opts`, as `whole`, is asked again, or edited to `edited`."""
    turn = frontend_text("chat-turn.js")
    kept = re.search(r"^const rerunOf = .*?^\}\);", turn, re.S | re.M).group(0)
    bubble = re.search(r"userBubble\.sent = (\{.*\});", turn).group(1)
    names = "sentAttachments, sentImages, sentDocuments, sentFiles, sentMediaFiles, sentBoards, sentAttachmentCards"
    again = re.search(r"^questionForBubble\.again = .*?^\};", frontend_text("chat-edit.js"), re.S | re.M).group(0)
    script = f"""{kept}
const questionForBubble = {{}}, [{names}] = [[7], [], [], [], [], [], []], opts = {json.dumps(opts)}, question = {json.dumps(whole)};
{again}
console.log(JSON.stringify(questionForBubble.again({bubble}, "Is this right?", {json.dumps(edited or "Is this right?")})));"""
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=False)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_the_same_words_go_out_whole_and_once():
    words, opts = _asked_again({"displayText": "Is this right?", "appended": SELECTION}, "Is this right?" + SELECTION)
    assert words == "Is this right?" + SELECTION
    assert "appended" not in opts and opts["displayText"] == "Is this right?" and opts["noteIds"] == [7]


def test_edited_words_keep_the_block_and_leave_the_skill():
    asked = {"displayText": "Is this right?", "appended": SELECTION, "skill": "Weekly review", "skillInputs": {"week": "1"}}
    words, opts = _asked_again(asked, "Is this right?" + SELECTION, "Is this wrong?")
    assert words == "Is this wrong?" and opts["appended"] == SELECTION and opts["noteIds"] == [7]
    assert "skill" not in opts and "displayText" not in opts


def test_a_skill_run_is_the_skill_again_and_is_not_planned():
    words, opts = _asked_again({"skill": "Weekly review", "skillInputs": {"week": "1"}}, "Is this right?")
    assert (words, opts["skill"], opts["skillInputs"], opts["skipPlanMode"]) == ("Is this right?", "Weekly review", {"week": "1"}, True)


def test_the_block_added_last_time_is_added_to_the_new_words():
    turn, helper = frontend_text("chat-turn.js"), frontend_text("chat-turn-stream.js")
    assert "Kit.withAppended(question, base, opts, typed)" in turn
    assert "question + opts.appended" in helper and "question.slice(base.length)" in helper
