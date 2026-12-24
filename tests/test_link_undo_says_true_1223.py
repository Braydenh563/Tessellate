"""Source text: the functions share the page's one scope, so they are cut out of their files and run in Node.

L-general-3737: a link the server would not take away or make was said to be gone or made, and a removed link came
back the other way round, without its kind, under an id its Redo then missed.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="needs Node")

STAND_INS = r"""
const calls = [], said = [], steps = [];
let refuse = false, next = 70;
const answer = async (path, options = {}) => {
  calls.push([options.method || "GET", path, options.body ? JSON.parse(options.body) : null]);
  if (refuse) throw Object.assign(new Error("The disk is full."), { status: 507 });
  return { id: 1, links: [{ entry_id: 2, link_id: (next += 1) }] };
};
const api = answer, apiJson = answer;
const toast = (words) => said.push(words);
const pushUndo = (label, undo, redo) => (steps.push({ label, undo, redo }), steps.at(-1));
const refreshEntries = async () => {}, renderGraph = () => {}, confirmDialog = async () => true;
const nounCount = (n, noun) => `${n} ${noun}${n === 1 ? "" : "s"}`;
"""


def _cut(name: str, start: str, end: str) -> str:
    text = (JS / name).read_text(encoding="utf-8")
    at = text.index(start)
    return text[at : text.index(end, at)]


def _run(body: str) -> dict:
    kit = _cut("undo-kit.js", "function pushLinkCreateUndo(", "//: **Any write whose inverse")
    popup = _cut("graph-popup.js", "async function graphRemoveLink(", "function closeGraphLinkPeek(")
    pairs = re.sub(r"(?m)^  ", "", _cut("graph-canvas-select.js", "  async function gcEachPair(", "  //: **A theme change fades"))
    script = f"{STAND_INS}\n{kit}\n{popup}\n{pairs}\n(async () => {{ {body} }})().then((out) => console.log(JSON.stringify(out)));"
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=False)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_a_link_that_would_not_go_is_not_said_to_be_removed():
    got = _run("refuse = true; const gone = await graphRemoveLink({ id: 9, target: 2 }, 1); return { gone, said, steps };")
    assert got == {"gone": False, "said": ["The disk is full."], "steps": []}


def test_a_removed_link_comes_back_whole_and_its_redo_takes_that_one():
    got = _run(
        "await graphRemoveLink({ id: 9, target: 2, link_type: 'supports', reason: 'Same trip', props: { page: 4 } }, 1);"
        "await steps[0].undo(); await steps[0].redo(); return calls;"
    )
    made = {"target_id": 2, "link_type": "supports", "reason": "Same trip", "props": {"page": 4}}
    assert got == [["DELETE", "/entries/1/links/9", None], ["POST", "/entries/1/links", made], ["DELETE", "/entries/1/links/72", None]]


def test_a_pair_that_fails_is_told_and_the_rest_still_go():
    got = _run(
        "const pairs = [{ from: 1, to: 2, linkId: 5 }, { from: 3, to: 4, linkId: 6 }]; refuse = true; let why = '';"
        "await gcUnlinkPairs(pairs).catch((error) => { why = error.message; }); return { why, asked: calls.length };"
    )
    assert got == {"why": "2 links of 2 could not be changed. The disk is full.", "asked": 2}


def test_a_second_try_sends_only_what_is_left():
    got = _run(
        "const pairs = [{ from: 1, to: 2, linkId: null }, { from: 3, to: 2, linkId: 6 }];"
        "await gcRelinkPairs(pairs); await gcUnlinkPairs(pairs); await gcUnlinkPairs(pairs);"
        "return calls.map((call) => call.slice(0, 2).join(' '));"
    )
    assert got == ["POST /entries/1/links", "DELETE /entries/1/links/71", "DELETE /entries/3/links/6"]


def test_the_graph_hands_over_a_links_own_properties(client):
    a, b, c = (client.post("/entries", json={"content": f"Note {word} here."}).json()["id"] for word in ("oak", "elm", "ash"))
    client.post(f"/entries/{a}/links", json={"target_id": b, "props": {"page": 4}})
    client.post(f"/entries/{a}/links", json={"target_id": c})
    links = {edge["target"]: edge for edge in client.get("/graph").json()["edges"] if edge.get("kind") == "link"}
    assert links[b]["props"] == {"page": 4} and "props" not in links[c]
