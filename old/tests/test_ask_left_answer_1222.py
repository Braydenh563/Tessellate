"""An answer the person has moved on from is not brought back (chat hunt, 2026-12-22).

Showing Ask again after a question failed put the answer before it, and its question, over the one just typed; and a
reload after New chat reopened the talk that had been closed.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR


def _run(body: str) -> list:
    late = (JS_DIR / "capture-ask-late.js").read_text(encoding="utf-8")
    more = (JS_DIR / "capture-ask-more.js").read_text(encoding="utf-8")
    reload = re.search(r"^async function askReloadAnswer\(.*?^\}", late, re.S | re.M).group(0)
    new_chat = re.search(r"^function newChat\(.*?^\}", more, re.S | re.M).group(0)
    script = f"""const kept = {{ "ask-open-question": JSON.stringify({{ q: "gym", at: 0 }}) }}, opened = [], focused = [];
Object.defineProperty(globalThis, "sessionStorage", {{ value: {{ getItem: (k) => kept[k] ?? null, setItem: (k, v) => {{ kept[k] = v; }}, removeItem: (k) => delete kept[k] }} }});
const els = {{}}, $ = (id) => (els[id] ??= {{ textContent: "", value: "", dataset: {{}}, classList: {{ add() {{}}, remove() {{}} }}, focus: () => focused.push(id) }});
const apiJson = async () => ({{ turns: [{{ id: 3, question: "gym", created_at: "2025-12-17T06:33:20+00:00" }}] }}), ensureModule = async () => true, viewAskHistoryTurn = (id) => opened.push(id), parseServerTime = (iso) => new Date(iso);
const stopAnswer = () => {{}}, renderAskTrail = stopAnswer, clearAskAnswerFoot = stopAnswer, loadSuggestions = stopAnswer, document = {{}};
let conversation = [], askTrail = [], askTrailPending = null, lastQuestion = "gym";
{reload}
{new_chat}
(async () => {{ {body}
console.log(JSON.stringify(opened)); }})();"""
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=False)
    assert done.returncode == 0, done.stderr[-500:]
    return json.loads(done.stdout)


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_a_question_in_the_box_is_not_written_over():
    """Runs the page's own code in node with stubs: no browser runs in this suite."""
    assert _run("await askReloadAnswer();") == [3], "an empty box still gets its answer back"
    assert _run('$("question").value = "the one that failed"; await askReloadAnswer();') == []


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_new_chat_is_still_new_after_a_reload():
    """Runs the page's own code in node with stubs: no browser runs in this suite."""
    assert _run("newChat(); await askReloadAnswer();") == []
