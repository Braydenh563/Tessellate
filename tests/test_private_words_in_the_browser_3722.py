"""A private note's words are never readable where they wait in the browser (L-general-3722, L-general-3172).

Measured before: the Capture box's draft, its title and tags, Quick note's, the capture card's and a note saved with
the server gone were all plain text in localStorage with Private pressed. They are sealed there now (kept-words.js,
quick-note.js's outbox) with the key held-files.js holds for files; an ordinary note's are kept as they were.
"""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR
from tests.test_held_files_page_3340 import HARNESS

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")

#: That page, with every listener kept (three scripts hear the lock), `prefs` in full (prefs.js itself) and the little
#: that quick-note.js reads. `fire` is an event on the document.
PAGE = (
    HARNESS.replace("addEventListener: (t, f) => { state.on[t] = f; }, dispatchEvent() {} },", "addEventListener: hear, dispatchEvent: (e) => fire(e.type, e) },")
    .replace("CustomEvent: class { constructor(type) { this.type = type; } }", "CustomEvent: class { constructor(type, init) { this.type = type; this.detail = init?.detail; } }")
    .replace("  const chips = {};", "  const chips = {}, heard = {}, hear = (t, f) => { (heard[t] ||= []).push(f); }, fire = (t, e = {}) => { for (const f of heard[t] || []) f(e); }; state.fire = fire;")
    .replace("vm.createContext(ctx);", "Object.assign(ctx, more(ctx, state)); vm.createContext(ctx);")
    + """
const more = (ctx, state) => ({
  prefs: { ...ctx.prefs, set: (k, v) => (state.noRoom ? false : (stored.set(k, String(v)), true)),
    setJSON: (k, v) => ctx.prefs.set(k, JSON.stringify(v)), json: (k, d) => (stored.has(k) ? JSON.parse(stored.get(k)) : d) },
  $: (id) => ctx.document.getElementById(id), btoa, localStorage: {}, setTimeout, clearTimeout, prefsCache: {}, spacesCache: [{ id: "shed", is_private: true }],
  activeSpaceId: () => state.space || "home", authToken: () => "t", onSurface() {}, loadEntries: async () => {}, pushEntryCreateUndo() {}, rewriteStagedUrls: (t) => t,
  apiJson: async (path, init) => {
    if (path !== "/kept-words/file-key" && state.gone) throw new TypeError("Failed to fetch");
    if (path === "/kept-words/file-key") return { ...(await ctx.fileKey()), ...(state.space === "shed" ? { use: "space", space: keyFor(2) } : {}) };
    state.sent.push([init.method, path, JSON.parse(init.body).content, init.headers || {}]);
    return { id: 9 };
  },
  fileKey: ctx.apiJson,
});
const atRest = () => JSON.stringify([...stored]);
"""
)
assert PAGE.count("state.fire = fire") == PAGE.count("more(ctx, state)); vm") == PAGE.count("dispatchEvent: (e) => fire") == PAGE.count("init?.detail") == 1


def _page(tmp_path, script: str, *files: str):
    source = tmp_path / "page.js"
    source.write_text("\n".join((JS_DIR / name).read_text(encoding="utf-8") for name in files), encoding="utf-8")
    out = subprocess.run(["node", "-e", PAGE + "(async () => {" + script + "; process.exit(0)})();", str(source)], capture_output=True, text=True, timeout=60, check=False)
    assert out.returncode == 0, out.stderr[-2000:]
    return json.loads(out.stdout)


WORDS = ("held-files.js", "kept-words.js")
OUTBOX = (*WORDS, "quick-note.js")


def test_a_private_draft_is_back_after_a_reload_and_was_never_readable(tmp_path):
    got = _page(tmp_path, """
const one = page(); await rest();
one.ctx.keepWords("captureDraft", "osprey nest", true); await rest();
const text = atRest(), two = page(); await rest();
two.ctx.keepWords("captureDraft", "", false); await rest();
say([text.includes("osprey"), text.includes("captureDraft|vault"), two.ctx.keepWords.read("captureDraft") ?? null, stored.has("sealedWords")])""", *WORDS)
    assert got == [False, True, None, False]
    back = _page(tmp_path, """
const one = page(); await rest();
one.ctx.keepWords("captureDraft", "osprey nest", true); await rest();
const two = page(); await rest();
say(two.ctx.keepWords.read("captureDraft"))""", *WORDS)
    assert back == "osprey nest"


def test_a_lock_empties_the_memory_and_leaves_only_the_seal_and_an_unlock_opens_it(tmp_path):
    assert _page(tmp_path, """
const one = page(), seen = []; await rest();
one.ctx.document.addEventListener("words-back", (e) => seen.push(e.detail.text));
one.ctx.keepWords("captureDraft", "osprey nest", true); await rest();
one.lockShown = true; one.key = "locked"; one.fire("lockscreen");
one.ctx.keepWords("captureDraft", "", false); // the purge empties the box: not the person letting the draft go
const locked = [one.ctx.keepWords.read("captureDraft") ?? null, atRest().includes("osprey"), stored.has("sealedWords")];
one.lockShown = false; one.key = "open"; one.fire("lockscreen"); await rest();
say([locked, seen])""", *WORDS) == [[None, False, True], ["osprey nest"]]


def test_typing_on_and_a_save_while_it_is_sealed_leave_no_old_words(tmp_path):
    assert _page(tmp_path, """
const one = page(); await rest();
one.ctx.keepWords("captureDraft", "first", true); one.ctx.keepWords("captureDraft", "second", true); await rest();
const two = page(); await rest();
const kept = two.ctx.keepWords.read("captureDraft");
two.ctx.keepWords("captureDraft", "third", true); two.ctx.keepWords("captureDraft", "", false); await rest(); // saved at once
say([kept, stored.has("sealedWords")])""", *WORDS) == ["second", False]


def test_with_no_key_nothing_is_written_and_it_is_said_once(tmp_path):
    assert _page(tmp_path, """
const one = page({ key: "gone" }); await rest();
one.ctx.keepWords("captureDraft", "osprey", true); await rest(); one.ctx.keepWords("captureDraft", "osprey nest", true); await rest();
say([atRest().includes("osprey"), stored.has("sealedWords"), one.said.length, one.said[0]])""", *WORDS) == [
        False, False, 1, "Your private draft is only in this window for now. Save before you close or reload."]


def test_a_private_spaces_draft_comes_back_only_in_a_private_space(tmp_path):
    assert _page(tmp_path, """
const one = page(); one.space = "shed"; one.fire("spacechange"); await rest();
one.ctx.keepWords("captureDraft", "osprey nest", true); await rest();
const two = page(); await rest();
const outside = two.ctx.keepWords.read("captureDraft") ?? null;
two.space = "shed"; two.fire("spacechange"); await rest();
say([outside, two.ctx.keepWords.read("captureDraft"), atRest().includes("captureDraft|space")])""", *WORDS) == [None, "osprey nest", True]


def test_a_private_note_waits_for_the_server_sealed_and_goes_in_whole(tmp_path):
    got = _page(tmp_path, """
const one = page(); await rest(); one.gone = true;
await one.ctx.createNoteSafely({ content: "osprey nest", private: true, tags: ["birds"] });
await one.ctx.createNoteSafely({ content: "shopping" });
const text = atRest(), two = page(); await rest();
await two.ctx.flushNoteOutbox(); await rest();
say([text.includes("osprey") || text.includes("birds"), text.includes("shopping"), two.sent.map((s) => s.slice(0, 3)), stored.has("noteOutbox")])""", *OUTBOX)
    assert got == [False, True, [["POST", "/entries", "osprey nest"], ["POST", "/entries", "shopping"]], False]


def test_a_private_notes_edit_waits_sealed_too(tmp_path):
    assert _page(tmp_path, """
const one = page(); await rest(); one.gone = true;
const kept = [await one.ctx.noteEditOutboxAdd(7, { content: "osprey one", base_hash: "A" }, true), await one.ctx.noteEditOutboxAdd(7, { content: "osprey two", base_hash: "B" }, true)];
const text = atRest(); one.gone = false; await one.ctx.flushNoteOutbox(); await rest();
say([kept, text.includes("osprey"), one.sent.map((s) => s.slice(0, 3)), stored.has("noteOutbox")])""", *OUTBOX) == [[True, True], False, [["PUT", "/entries/7", "osprey two"]], False]


def test_a_note_of_a_private_space_waits_for_that_space(tmp_path):
    """It went into whichever space was open when the server answered, an ordinary one included."""
    assert _page(tmp_path, """
const one = page(); one.space = "shed"; one.fire("spacechange"); await rest(); one.gone = true;
await one.ctx.createNoteSafely({ content: "osprey nest" });
const text = atRest(); one.gone = false; one.space = "home"; await one.ctx.flushNoteOutbox(); await rest();
const away = one.sent.length; one.space = "shed"; await one.ctx.flushNoteOutbox(); await rest();
say([text.includes("osprey"), away, one.sent, stored.has("noteOutbox")])""", *OUTBOX) == [
        False, 0, [["POST", "/entries", "osprey nest", {"X-Workspace-ID": "shed"}]], False]


def test_with_no_key_a_private_note_is_not_held_so_its_words_stay_in_the_box(tmp_path):
    assert _page(tmp_path, """
const one = page({ key: "gone" }); await rest(); one.gone = true; let held = true;
await one.ctx.createNoteSafely({ content: "osprey nest", private: true }).catch(() => { held = false; });
say([held, atRest().includes("osprey")])""", *OUTBOX) == [False, False]


@pytest.mark.parametrize(
    ("name", "line"),
    [
        ("settings-wiring.js", 'noteBoxPrivate.keep("entry-content");'),
        ("attach-accept.js", 'noteBoxPrivate.keep("entry-content");'),
        ("quick-note.js", "prefs.words(QUICK_NOTE_DRAFT_KEY, quickNoteBox().value, noteBoxPrivate("),
        ("capture-card.js", "prefs.words(CAPTURE_DRAFT_KEY, "),
    ],
)
def test_every_note_box_keeps_its_draft_through_the_one_door(name, line):
    text = (JS_DIR / name).read_text(encoding="utf-8")
    assert line in text
    for key in ('"captureDraft', '"quickNoteDraft"', "QUICK_NOTE_DRAFT_KEY", "CAPTURE_DRAFT_KEY"):
        assert f"prefs.set({key}," not in text and f'prefs.set({key}",' not in text
