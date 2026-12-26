"""Next questions that arrive late are for an answer that has gone (chat hunt, 2026-12-22).

Asked again before they came, the strip under the new answer showed the old answer's questions, then both sets.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_only_the_answer_on_screen_gets_its_next_questions():
    """Runs the page's own code in node with stubs: no browser runs in this suite."""
    js = (JS_DIR / "ask-compose.js").read_text(encoding="utf-8")
    render = re.search(r"^  async function renderAskFollowups\(.*?^  \}", js, re.S | re.M).group(0)
    script = f"""const drawn = [], waiting = [];
const node = () => ({{ replaceChildren() {{}}, classList: {{ add() {{}}, remove() {{}} }}, setAttribute() {{}}, appendChild: (child) => (child.pick && drawn.push(child.pick), child) }});
const $ = node, document = {{ createElement: node }}, window = {{ AnswerKit: {{ askableQuotes() {{}} }} }}, clipFor = (name, text) => text, chip = (pick) => Object.assign(node(), {{ pick }});
const apiJson = () => new Promise((resolve) => waiting.push(resolve)), settle = () => new Promise((resolve) => setTimeout(resolve));
let askOfferAsks = null, askController = null, lastQuestion = "one", conversation = [{{ question: "one" }}], askTrail = [], askTrailPending = null;
{render}
(async () => {{
  renderAskFollowups("one", "first answer");
  lastQuestion = "two"; askController = {{}}; waiting[0](["about one"]); await settle();
  askController = null; conversation.push({{ question: "two" }}); renderAskFollowups("two", "second answer"); waiting[1](["about two"]); await settle();
  console.log(JSON.stringify(drawn));
}})();"""
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=False)
    assert done.returncode == 0, done.stderr[-400:]
    assert json.loads(done.stdout) == ["about two"]
