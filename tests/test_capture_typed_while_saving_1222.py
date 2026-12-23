"""Words typed while a note is being saved stay in the box (hunt 2026-12-22).

The Capture box keeps taking keys while Save waits for the server or for a
picture to go up ("keep writing"), and the answer then emptied it: measured
with a 2 s POST, " and a second thought typed while it saves" was gone from
the box, from the draft and from the saved note.
"""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def _read(name: str) -> str:
    return (JS_DIR / name).read_text(encoding="utf-8")


def _function(source: str, head: str) -> str:
    start = source.index(head)
    return source[start : source.index("\n}\n", start) + 3]


STUBS = """
const box = (value = "") => ({ value, children: [], dataset: {}, classList: { add() {}, remove() {}, contains() { return false; }, toggle() {} },
  append() {}, replaceChildren() {}, addEventListener() {}, dispatchEvent() {}, setSelectionRange() {} });
const fields = {};
const $ = (id) => (fields[id] ??= box());
class Event { constructor(type) { this.type = type; } }
const noop = () => {}, stored = {};
const prefs = { set: (k, v) => { stored[k] = v; }, remove: (k) => { delete stored[k]; }, words: (k, v) => (v.trim() ? prefs.set(k, v) : prefs.remove(k)) };
const noteBoxPrivate = { draft: [["entry-content", "captureDraft"], ["entry-title", "captureDraftTitle"], ["entry-tags", "captureDraftTags"]] };
const withTitle = (content, title) => content, captureNeedsWords = noop;
captureNeedsWords.overLimit = () => false;
const createNoteSafely = {}, resolveCategoryChoice = async () => null, setLabel = noop, drawSidebar = {};
let prefsCache = {}, modelStatus = null, answer = null, fail = null, posted = null;
const captureDocuments = new Set();
let captureStagedFiles = [], captureStagedImages = [], revoked = [];
const URL = { revokeObjectURL: (u) => revoked.push(u) }, STAGED_URL_PREFIX = "staged:";
const apiJson = (path, options) => { posted = JSON.parse(options.body).content; return new Promise((ok, no) => { answer = ok; fail = no; }); };
const api = async () => {}, filedByText = () => "Saved.", pushUndo = noop, pushEntryCreateUndo = noop, watchFiling = noop, nameMarkBuddyFiled = noop;
const uploadStagedFiles = noop, toast = noop, focusCaptureBox = noop, refreshEntries = async () => {}, loadSuggestions = noop, offerJumpToNewNote = noop;
const renderEntryAttachmentChips = noop, autoGrow = noop, renderCaptureDocuments = noop, clearCaptureTagSuggestions = noop, renderCaptureFiles = noop;
const noteOutboxAdd = async () => true;
const commitCaptureImages = async () => Object.fromEntries(captureStagedImages.map((i) => [i.key, "/media/" + i.key]));
const settle = async () => { for (let i = 0; i < 30; i++) await null; };
"""


def _node(script: str):
    save, wiring = _read("capture-save.js"), _read("settings-wiring.js")
    parts = [STUBS, _function(_read("capture-ask-more.js"), "function resetCaptureForm(")]
    parts += [_function(wiring, f"function {name}(") for name in ("stagedImageUrl", "rewriteStagedUrls")]
    parts.append(_function(save, "function clearStagedImages("))
    parts.append(save[save.index("async function heldOffline(") :])
    out = subprocess.run(["node", "-e", "\n".join(parts) + script], capture_output=True, text=True, timeout=30, check=False)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


@pytest.mark.parametrize("save", ["saveEntry", "saveEntryAsDraft"])
@pytest.mark.parametrize("end", ["answer({ id: 1 })", 'fail(new TypeError("gone"))'])
def test_words_typed_while_saving_are_the_next_note(save, end):
    got = _node(
        f"""
(async () => {{
  $("entry-content").value = "First thought"; $("entry-title").value = "Shed"; $("entry-tags").value = "home";
  const saving = {save}(); await settle();
  $("entry-content").value += "\\n\\nSecond thought";
  {end}; await saving;
  console.log(JSON.stringify([posted, $("entry-content").value, $("entry-title").value, $("entry-tags").value]));
}})();
"""
    )
    assert got == ["First thought", "Second thought", "", ""]


def test_text_changed_in_the_middle_is_kept_whole_and_an_untouched_box_is_emptied():
    script = """
(async () => {
  const left = [];
  for (const now of ["Edited thought", "First thought"]) {
    $("entry-content").value = "First thought"; $("entry-title").value = "";
    const saving = saveEntry(); await settle();
    $("entry-content").value = now;
    answer({ id: 1 }); await saving;
    left.push($("entry-content").value);
  }
  console.log(JSON.stringify(left));
})();
"""
    assert _node(script) == ["Edited thought", ""]


def test_a_picture_added_while_saving_stays_staged():
    script = """
(async () => {
  const pic = (key) => ({ key, objectUrl: "blob:" + key });
  captureStagedImages = [pic("a")];
  $("entry-content").value = "![a](staged:a)";
  const saving = saveEntry(); await settle();
  captureStagedImages.push(pic("b"));
  $("entry-content").value += "\\n![b](staged:b)";
  answer({ id: 1 }); await saving;
  console.log(JSON.stringify([posted, $("entry-content").value, captureStagedImages.map((i) => i.key), revoked]));
})();
"""
    assert _node(script) == ["![a](/media/a)", "![b](staged:b)", ["b"], ["blob:a"]]
