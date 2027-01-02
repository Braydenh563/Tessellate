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
  append() {}, replaceChildren() {}, addEventListener() {}, dispatchEvent() {}, setSelectionRange() {}, scrollIntoView() {} });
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
const uploadStagedFiles = noop, toast = noop, loadSuggestions = noop;
let focusCaptureBox = noop, refreshEntries = async () => {}, offerJumpToNewNote = noop;
const renderEntryAttachmentChips = noop, autoGrow = noop, renderCaptureDocuments = noop, clearCaptureTagSuggestions = noop, renderCaptureFiles = noop;
const noteOutboxAdd = async () => true;
const window = globalThis;
const commitCaptureImages = async () => Object.fromEntries(captureStagedImages.map((i) => [i.key, "/media/" + i.key]));
const settle = async () => { for (let i = 0; i < 30; i++) await null; };
"""


def _node(script: str):
    save, wiring = _read("capture-save.js"), _read("settings-wiring.js") + _read("notes-list-late.js")
    parts = [STUBS, _function(_read("prefs.js"), "function heldUntil("), _function(_read("capture-ask-more.js"), "function resetCaptureForm(")]
    parts += [_function(wiring, f"function {name}(") for name in ("stagedImageUrl", "rewriteStagedUrls")]
    parts.append(_function(save, "function clearStagedImages("))
    parts.append(_function(save, "async function captureCarries("))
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


def test_the_saved_line_offers_its_buttons_before_the_list_is_read_again():
    # The filing's answer turns "Go to it" into "Choose category" (`settleCaptureStatus`): offered after a slow
    # list, the button came too late and the choice was never there (main, 2026-12-25, first-run.spec.js).
    script = """
(async () => {
  let listed = false, offered = null;
  refreshEntries = () => new Promise(() => { listed = true; });
  offerJumpToNewNote = (saved) => { offered = saved.id; };
  $("entry-content").value = "First thought";
  saveEntry(); await settle();
  answer({ id: 7 }); await settle();
  console.log(JSON.stringify([listed, offered]));
})();
"""
    assert _node(script) == [True, 7]


@pytest.mark.parametrize("save", ["saveEntry", "saveEntryAsDraft"])
@pytest.mark.parametrize(("begun", "focused"), [("", 1), ("entry-title", 0), ("entry-tags", 0)])
def test_a_next_note_begun_in_the_title_or_the_tags_keeps_the_caret(save, begun, focused):
    script = f"""
(async () => {{
  let focused = 0; focusCaptureBox = () => {{ focused += 1; }};
  $("entry-content").value = "First thought"; $("entry-title").value = ""; $("entry-tags").value = "";
  const saving = {save}(); await settle();
  if ({json.dumps(begun)}) $({json.dumps(begun)}).value = "Next";
  answer({{ id: 1 }}); await saving;
  console.log(JSON.stringify(focused));
}})();
"""
    assert _node(script) == focused


@pytest.mark.parametrize(("unless", "inside", "expected"), [(True, True, 0), (True, False, 1), (False, True, 1)])
def test_the_opening_tab_leaves_a_field_you_are_in(unless, inside, expected):
    source = _function(_read("capture-ask-more.js"), "function focusCaptureBox(")
    out = subprocess.run(["node", "-e", f"""
let focused = 0;
const $ = () => ({{ focus() {{ focused += 1; }} }}), noteSurfaceIfAny = () => null;
const document = {{ activeElement: {{ closest: () => {json.dumps(inside)} }} }};
{source}
focusCaptureBox({{ unlessTyping: {json.dumps(unless)} }});
console.log(focused);
"""], capture_output=True, text=True, timeout=30, check=False)
    assert out.returncode == 0, out.stderr
    assert json.loads(out.stdout) == expected
