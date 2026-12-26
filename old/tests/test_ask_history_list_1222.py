"""The Ask history list shows each question once and keeps its place (chat hunt, 2026-12-22).

Show more pressed twice added one page twice and skipped the next, a slow search could land over a newer one, and
pinning or deleting a row cut the list back to its first page with the keyboard's place lost.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR


def _run(body: str) -> list:
    js = (JS_DIR / "ask-history.js").read_text(encoding="utf-8")
    load = re.search(r"^  async function loadAskHistoryPage\(.*?^  \}", js, re.S | re.M).group(0)
    state = "\n".join(re.findall(r"^  let askHistory(?:Offset|Total|Load) = 0;", js, re.M))
    script = f"""const ASK_HISTORY_PAGE = 2, waiting = [], focused = [];
const document = {{ activeElement: null }};
const askHistoryRow = (turn) => ({{ id: turn.id, dataset: {{ id: String(turn.id) }}, focus: () => focused.push(`row ${{turn.id}}`), querySelector: (css) => ({{ focus: () => focused.push(`${{css}} ${{turn.id}}`) }}) }});
const els = {{}}, $ = (id) => (els[id] ??= {{ value: "", dataset: {{}}, children: [], textContent: "", classList: {{ toggle() {{}} }}, replaceChildren() {{ this.children = []; }}, appendChild(row) {{ this.children.push(row); }} }});
const apiJson = (path) => new Promise((resolve) => {{ const p = new URLSearchParams(path.split("?")[1]), at = Number(p.get("offset")), n = Number(p.get("limit")); waiting.push(() => resolve({{ total: 8, turns: Array.from({{ length: Math.min(n, 8 - at) }}, (_, i) => ({{ id: at + i }})) }})); }});
const settle = () => new Promise((resolve) => setTimeout(resolve)), ids = () => $("ask-history-list").children.map((row) => row.id);
{state}
{load}
(async () => {{ const out = [], answer = async (n) => {{ waiting[n](); await settle(); }};
loadAskHistoryPage(true); await answer(0);
{body}
console.log(JSON.stringify(out)); }})();"""
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=False)
    assert done.returncode == 0, done.stderr[-400:]
    return json.loads(done.stdout)


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_show_more_twice_adds_the_next_page_once():
    """Runs the page's own code in node with stubs: no browser runs in this suite."""
    assert _run("loadAskHistoryPage(false); loadAskHistoryPage(false); await answer(1); await answer(2); out.push(ids());") == [[0, 1, 2, 3]]


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_the_newest_search_wins():
    """Runs the page's own code in node with stubs: no browser runs in this suite."""
    assert _run("loadAskHistoryPage(false); loadAskHistoryPage(true); await answer(2); await answer(1); out.push(ids());") == [[0, 1]]


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_a_changed_row_leaves_the_list_as_long_and_the_focus_on_it():
    """Runs the page's own code in node with stubs: no browser runs in this suite."""
    got = _run("""loadAskHistoryPage(false); await answer(1);
const row = $("ask-history-list").children[2]; document.activeElement = { className: "icon-btn ask-history-pin active", closest: () => row };
loadAskHistoryPage("again"); await answer(2); out.push(ids(), focused);""")
    assert got == [[0, 1, 2, 3], [".ask-history-pin 2"]]
