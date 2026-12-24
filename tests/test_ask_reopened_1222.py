"""An answer opened from Ask history is the answer in hand (chat hunt, 2026-12-22).

Its Save as a note kept the answer that was on screen before it, a next question was sent without it, after a reload its
options were missing, and pressing one while another was being written mixed the two.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR

HISTORY = (JS_DIR / "ask-history.js").read_text(encoding="utf-8")


def _open(body: str) -> dict:
    helper = re.search(r"^  function askTurnInHand\(.*?^  \}", HISTORY, re.S | re.M)
    view = re.search(r"^  async function viewAskHistoryTurn\(.*?^  \}", HISTORY, re.S | re.M).group(0)
    script = f"""const said = [], shown = [], waiting = {{}}, box = {{}};
const any = new Proxy(function () {{}}, {{ get: (t, k) => (k === Symbol.iterator ? function* () {{}} : k === "then" ? undefined : any), apply: () => any, set: () => true }});
const rows = (id) => ({{ id, question: `q${{id}}`, answer: `a${{id}}`, raw_results: [], grounding: [{{ note_id: 4 }}, {{ note_id: 4 }}, {{}}] }});
const outer = {{ apiJson: (path) => new Promise((resolve) => {{ waiting[path.split("/").pop()] = resolve; }}), toast: (text) => said.push(text), renderMarkdown: (el, text) => shown.push(text),
  show: (...ids) => ids.includes("ask-answer-more") && said.push("options"), ensureModule: async () => true, askQuestion: {{ menu: () => said.push("menu") }}, relativeTime: () => "", SEARCH_MODE_LABELS: {{}},
  askController: null, askKept: {{ text: "before" }}, conversation: [{{ question: "q9", answer: "a9" }}], askTrail: [0], askTrailPending: [0], lastQuestion: "q9", renderAskTrail: () => said.push("trail") }};
const page = new Proxy(outer, {{ has: (t, k) => !["Set", "Object", "Number", "Promise", "console", "waiting", "rows", "said", "shown", "open"].includes(k), get: (t, k) => (k === Symbol.unscopables ? undefined : k in t ? t[k] : any), set: (t, k, v) => ((t[k] = v), true) }});
let open;
with (page) {{ open = (() => {{ let askHistoryOpening = 0; {helper.group(0) if helper else ""}
{view}
return viewAskHistoryTurn; }})(); }}
const settle = () => new Promise((resolve) => setTimeout(resolve));
(async () => {{ {body}
await settle(); console.log(JSON.stringify({{ said, shown, kept: outer.askKept, talk: outer.conversation.map((t) => t.question), trail: outer.askTrail }})); }})();"""
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=False)
    assert done.returncode == 0, done.stderr[-600:]
    return json.loads(done.stdout)


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_what_is_kept_and_followed_up_is_the_opened_answer():
    got = _open('open(1); waiting["1"](rows(1));')
    assert got["kept"] == {"question": "q1", "text": "a1", "noteIds": [4]}
    assert got["talk"] == ["q9", "q1"] and got["trail"] == []
    assert got["said"] == ["trail", "options", "menu"]


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_the_last_one_pressed_is_the_one_that_opens():
    got = _open('open(1); open(2); waiting["2"](rows(2)); await settle(); waiting["1"](rows(1));')
    assert got["shown"] == ["a2"] and got["kept"]["text"] == "a2"


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_an_answer_being_written_is_not_written_over():
    got = _open('outer.askController = {}; open(1); waiting["1"](rows(1));')
    assert got["shown"] == [] and got["said"] == ["An answer is being written. Stop it or wait, then open this one."]


def test_what_stood_beside_the_last_answer_goes_with_it():
    """Read from source: the wiring between files, which only a browser would run end to end."""
    more = (JS_DIR / "capture-ask-more.js").read_text(encoding="utf-8")
    clear = re.search(r"^function clearAskAnswerFoot\(\) \{.*?^\}", more, re.S | re.M).group(0)
    for part in ("ask-pre", "ask-notes", "ask-chart"):
        assert f'"{part}"' in clear, part
