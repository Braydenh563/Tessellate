"""Source text: `lockNow` is lifted from app.js and run in node; the reload itself was measured in a browser.
Lock empties the page by loading it afresh (audit 1222: c1, a2, a3).

`purgeLockedContent` clears the elements it names, and the words stayed in every panel nobody had named: seven
panels read out by a screen reader, an open board's cards, 207 notes in `allEntries` and two dozen caches more.
A new page holds none of it, whatever is added next. The words typed and not saved are sealed first, so the
reload never happens when it would lose something.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest
from tests._app_js import app_js_text

ROOT = Path(__file__).resolve().parent.parent
needs_node = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def _lock_now(*, kept: bool = True, told: bool = True, recording: bool = False) -> dict:
    js = app_js_text()
    start = js.index("async function lockNow() {")
    body = js[start : js.index("\n}\n", start) + 3]
    vault = (ROOT / "frontend/js/vault-unlock.js").read_text(encoding="utf-8")
    afresh = vault[vault.index("function loadAfresh() {") :]
    afresh = afresh[: afresh.index("\n  }\n") + 5]
    script = f"""
const said = [], store = {{}};
let locks = 0, lockedByHand = false, vaultOpen = true;
const els = {{}};
const $ = (id) => (els[id] ||= {{ classList: {{ add() {{}} }} }});
const localStorage = {{ removeItem() {{}} }};
const sessionStorage = {{ setItem: (key, value) => {{ store[key] = value; }} }};
const location = {{ reload: () => said.push("reload") }};
const recordingLive = () => {json.dumps(recording)};
const typedWords = async (action) => {{ if (action === "afresh") return loadAfresh(); said.push("sealed"); if (!{json.dumps(kept)}) return false; return true; }};
const api = async () => {{ said.push("locked"); if (!{json.dumps(told)}) throw new Error("down"); }};
const purgeLockedContent = () => said.push("purged");
const showLockScreen = () => said.push("cover");
{afresh}
{body}
lockNow().then(() => console.log(JSON.stringify({{ said, store, readOnly: Boolean(els["lock-password"]?.readOnly) }})));
"""
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


@needs_node
def test_lock_seals_covers_and_then_loads_the_page_afresh():
    got = _lock_now()
    assert got["said"] == ["sealed", "locked", "purged", "cover", "reload"]
    assert got["store"] == {"locked-by-hand": "1"}
    #: A password typed before the reload lands would go with the page.
    assert got["readOnly"] is True


@needs_node
@pytest.mark.parametrize("case", [{"kept": False}, {"told": False}, {"recording": True}])
def test_nothing_is_loaded_afresh_when_that_would_lose_something(case):
    """Words that could not be sealed, a server that is not there, a recording in hand: emptied and covered only."""
    got = _lock_now(**case)
    assert got["said"] == ["sealed", "locked", "purged", "cover"]
    assert got["store"] == {} and got["readOnly"] is False


def test_the_load_after_a_lock_starts_no_session_of_its_own():
    """The next load opens without a password where that is offered: not the one Lock makes."""
    js = app_js_text()
    assert 'let lockedByHand = sessionStorage.getItem("locked-by-hand");\nsessionStorage.removeItem("locked-by-hand");' in js
    assert "if (autoSessionOffered && !lockedByHand) {" in js


def test_the_page_behind_the_lock_screen_is_inert():
    """a3: the page under the cover was still in the accessibility tree, and Tab reached it."""
    js = app_js_text()
    quiet = js[js.index("lockSeen.quiet = () => {") :]
    quiet = quiet[: quiet.index("\n};\n")]
    assert "el.inert = behind" in quiet
    named = re.search(r"body > :is\(([^)]*)\)", quiet).group(1)
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    for tag in ("header", "main", "footer"):
        assert tag in named and re.search(rf"^  <{tag}\b", html, re.M)
    #: A recording goes on while locked, so its Stop button stays in reach.
    assert "recording-dock" not in named


def test_an_open_document_is_offered_its_sealed_copy_after_the_load():
    """The document is back by its address before the sealed copies are."""
    surface = (ROOT / "frontend/js/documents-kept.js").read_text(encoding="utf-8")
    assert 'document.addEventListener("typed-words-back", () => currentDoc && !docDirty && offerKeptDocEdit(currentDoc));' in surface
    engine = (ROOT / "frontend/js/documents-cm-load.js").read_text(encoding="utf-8")
    assert 'docWatchLock.locked = !overlay.classList.contains("hidden") && overlay.dataset.mode !== "prompt";' in engine


# --- this tab's own storage (L-general-3830) ----------------------------------------

#: Keys that hold words, gone at a lock; anything else a file writes must be in `TAB_KEEPS`, which says it holds none.
HOLDS_WORDS = {"obj-tray", "note-filter", "ask-open-question", "chat-box", "doc-prose-ignored"}


def test_every_tab_storage_key_is_kept_on_purpose_or_goes():
    """`sessionStorage` outlives the reload: the tray's note titles and the filter's words were readable behind the lock."""
    unlock = (ROOT / "frontend/js/vault-unlock.js").read_text(encoding="utf-8")
    keeps = set(re.findall(r'"([^"]+)"', re.search(r"const TAB_KEEPS = \[(.*?)\];", unlock, re.S).group(1)))
    written = set()
    for path in sorted((ROOT / "frontend/js").glob("*.js")):
        js = path.read_text(encoding="utf-8")
        for name in re.findall(r"sessionStorage\.setItem\(([^,]+),", js):
            literal = re.fullmatch(r'"([^"]+)"', name.strip())
            written.add(literal.group(1) if literal else re.search(rf'\b{re.escape(name.strip())} = "([^"]+)"', js).group(1))
    assert {"obj-tray", "note-filter"} <= written
    assert written - keeps == HOLDS_WORDS
    assert not keeps & HOLDS_WORDS


@needs_node
def test_a_lock_drops_the_words_of_the_tab_and_a_key_nobody_listed():
    unlock = (ROOT / "frontend/js/vault-unlock.js").read_text(encoding="utf-8")
    body = unlock[unlock.index("  const TAB_KEEPS") : unlock.index("  const fieldsOf")]
    script = f"""
const document = {{ dispatchEvent() {{}} }};
globalThis.sessionStorage = {{ removeItem(key) {{ delete this[key]; }} }};
Object.defineProperty(sessionStorage, "removeItem", {{ enumerable: false }});
for (const key of ["obj-tray", "note-filter", "ask-open-question", "written-next-year", "doc-focus"]) sessionStorage[key] = "x";
{body}
dropTabWords();
console.log(JSON.stringify(Object.keys(sessionStorage)));
"""
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    assert json.loads(out.stdout) == ["doc-focus"]


def test_every_lock_drops_them_before_anything_else_can_fail():
    js = app_js_text()
    purge = js[js.index("function purgeLockedContent() {") :]
    assert 'typedWords("drop")' in purge[: purge.index("\n}\n")]
