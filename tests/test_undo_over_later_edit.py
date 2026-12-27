"""An Undo pressed after the text was edited again leaves that edit alone (L-general-9200).

Every Undo that puts a note's text back goes through `pushEntriesPutUndo`
(undo-kit.js): it reads the text there now, and writes only over the text its own step left,
with that reading's hash as `base_hash` so the server refuses a change that
arrives between the two. Run under node against a fake notebook.
"""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text

NODE = shutil.which("node")


def _function(name: str, file: str) -> str:
    text = frontend_text(file)
    start = text.index(f"function {name}(")
    if text[:start].endswith("async "):
        start -= len("async ")
    return text[start : text.index("\n}\n", start) + 3]


def _run(body: str) -> object:
    if not NODE:
        pytest.skip("node is not installed")
    script = f"""
const note = {{ content: "one", content_hash: "h:one" }};
const set = (text) => {{ note.content = text; note.content_hash = "h:" + text; }};
const api = async (path, opts) => {{
  if (!opts || opts.method !== "PUT") return {{ ...note }};
  const sent = JSON.parse(opts.body);
  if (sent.base_hash && sent.base_hash !== note.content_hash) throw Object.assign(new Error("409"), {{ detail: {{ code: "edit_conflict" }} }});
  if (sent.content !== undefined) set(sent.content);
  return {{ ...note }};
}};
const apiJson = api;
const said = [];
const toast = Object.assign((m) => said.push(m), {{ refused: new Set() }});
const refreshEntries = async () => {{}};
let step;
const pushUndo = (label, undo, redo) => (step = {{ undo, redo }});
{_function("pushEntriesPutUndo", "undo-kit.js")}
{_function("pushEntryPutUndo", "status.js")}
const attempt = async (turn) => {{ try {{ await step[turn](); return "done"; }} catch (e) {{ return e.refused ? "refused" : String(e); }} }};
(async () => {{ {body} }})();
"""
    out = subprocess.run([NODE, "-"], input=script, capture_output=True, text=True, timeout=60, check=True)
    return json.loads(out.stdout.strip().splitlines()[-1])


@pytest.mark.parametrize(
    "push",
    [
        'pushEntryPutUndo(1, "x", { content: "one" }, { content: "two" })',
        'pushEntriesPutUndo("x", [{ id: 1, before: { content: "one" }, after: { content: "two" } }])',
    ],
)
def test_undo_and_redo_run_over_their_own_text_and_no_other(push):
    got = _run(
        f"""
set("two"); {push};
const out = [await attempt("undo"), note.content, await attempt("redo"), note.content];
set("two, and typed since"); out.push(await attempt("undo"), note.content);
set("one, and typed since"); out.push(await attempt("redo"), note.content);
console.log(JSON.stringify(out));
"""
    )
    assert got == ["done", "one", "done", "two", "refused", "two, and typed since", "refused", "one, and typed since"]


def test_a_step_that_changes_no_text_is_not_checked():
    got = _run(
        """
pushEntryPutUndo(1, "x", { pinned: false }, { pinned: true });
set("typed since");
console.log(JSON.stringify([await attempt("undo"), note.content]));
"""
    )
    assert got == ["done", "typed since"]


@pytest.mark.parametrize("file", ["meetings-wrap.js", "meetings.js"])
def test_the_meeting_undos_go_through_the_same_store(file):
    """Source text: each of these needs a running sheet to press."""
    assert "pushEntriesPutUndo(" in frontend_text(file)
