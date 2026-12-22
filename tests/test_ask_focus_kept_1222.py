"""Stop and New chat in Ask leave the keyboard in the question box (chat hunt, 2026-12-22).

Both buttons hide as they are pressed, and the focus fell to the page: the next Tab started from the top of the app.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_new_chat_hands_its_focus_to_the_box():
    """Runs the page's own code in node with stubs: no browser runs in this suite."""
    more = (JS_DIR / "capture-ask-more.js").read_text(encoding="utf-8")
    new_chat = re.search(r"^function newChat\(.*?^\}", more, re.S | re.M).group(0)
    script = f"""const focused = [], els = {{}}, $ = (id) => (els[id] ??= {{ id, dataset: {{}}, classList: {{ add() {{}}, remove() {{}} }}, focus: () => focused.push(id) }});
const none = () => {{}}, stopAnswer = none, renderAskTrail = none, clearAskAnswerFoot = none, loadSuggestions = none, document = {{ activeElement: null }};
let conversation, askTrail, askTrailPending, lastQuestion;
{new_chat}
newChat(); const quiet = focused.length; document.activeElement = $("new-chat-btn"); newChat();
console.log(JSON.stringify([quiet, focused]));"""
    assert json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout) == [0, ["question"]]


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_a_stopped_question_takes_the_focus_only_when_nothing_has_it():
    """Runs the page's own code in node with stubs: no browser runs in this suite."""
    js = (JS_DIR / "ask-browser.js").read_text(encoding="utf-8")
    line = re.search(r"^    setTimeout\(.*\);$", js, re.M)
    assert line, "nothing takes the focus"
    script = f"""const log = [], $ = (id) => ({{ focus: () => log.push(id) }}), document = {{ activeElement: {{ offsetParent: null }} }}, setTimeout = (run) => run();
const run = () => {{ {line.group(0)} }};
run(); document.activeElement = {{ offsetParent: 1 }}; run(); console.log(JSON.stringify(log));"""
    assert json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout) == ["question"]
