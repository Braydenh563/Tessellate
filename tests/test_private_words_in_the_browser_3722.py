"""A private note's words are never readable where they wait in the browser (L-general-3722, L-general-3172).

Measured before: the Capture box's draft, its title and tags, Quick note's, the capture card's and a note saved with
the server gone were all plain text in localStorage with Private pressed. They are sealed there now (kept-words.js,
quick-note.js's outbox) with the key held-files.js holds for files; an ordinary note's are kept as they were.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR
from tests._js_run import function
from tests.test_held_files_page_3340 import HARNESS

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")

#: That page, with every listener kept (three scripts hear the lock), `prefs` in full (prefs.js itself) and the little
#: that quick-note.js reads. `fire` is an event on the document.
PAGE = (
    HARNESS.replace("addEventListener: (t, f) => { state.on[t] = f; }, dispatchEvent() {} },", "addEventListener: hear, dispatchEvent: (e) => (fire(e.type, e), !e.no) },")
    .replace("CustomEvent: class { constructor(type) { this.type = type; } }", "CustomEvent: class { constructor(type, init) { this.type = type; this.detail = init?.detail; } preventDefault() { this.no = true; } }")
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
    if (path === "/kept-words/file-key") return { ...(await ctx.fileKey()), ...(state.keys || {}), ...(["shed", "barn"].includes(state.space) ? { use: "space", space: keyFor(2) } : {}) };
    state.sent.push([init.method, path, JSON.parse(init.body).content, init.headers || {}]);
    return { id: 9 };
  },
  fileKey: ctx.apiJson,
  api: { later: (error) => !error.status || Boolean(error.isLockout) || error.status >= 500 || error.status === 429 },
  heldUntil,
});
const atRest = () => JSON.stringify([...stored]);
"""
    + function("prefs.js", "heldUntil")
    + "\n"
)
assert PAGE.count("state.fire = fire") == PAGE.count("more(ctx, state)); vm") == PAGE.count("dispatchEvent: (e) => (fire") == PAGE.count("init?.detail") == 1


def _page(tmp_path, script: str, *files: str):
    source = tmp_path / "page.js"
    source.write_text("\n".join((JS_DIR / name).read_text(encoding="utf-8") for name in files), encoding="utf-8")
    out = subprocess.run(["node", "-e", PAGE + "(async () => {" + script + "; process.exit(0)})();", str(source)], capture_output=True, text=True, timeout=60, check=False)
    assert out.returncode == 0, out.stderr[-2000:]
    #: `X-Held-For` is how long the change really waited: here only that it is said.
    return json.loads(re.sub(r'("X-Held-For":\s*)"\d+"', r'\1"*"', out.stdout))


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


def test_what_a_private_space_had_typed_stays_there_when_it_is_left(tmp_path):
    """It stayed in the one box on the page, and the ordinary space's next pause wrote it to storage readable."""
    assert _page(tmp_path, """
const one = page(), seen = [], go = (id, from) => { one.space = id; one.fire("spacechange", { detail: { id, from } }); };
for (const name of ["words-away", "words-back"]) one.ctx.document.addEventListener(name, (e) => seen.push([name, e.detail.text]));
await rest(); go("shed", "home"); await rest();
one.ctx.keepWords("captureDraft", "osprey nest", true); await one.ctx.keepWords.settled();
go("home", "shed"); await rest(); const outside = one.ctx.keepWords.read("captureDraft") ?? null;
one.ctx.keepWords("captureDraft", "", false); await rest(); // the emptied box: not the draft let go
go("shed", "home"); await rest();
say([outside, seen, one.ctx.keepWords.read("captureDraft")])""", *WORDS) == [
        None, [["words-away", "osprey nest"], ["words-back", "osprey nest"]], "osprey nest"]


def test_words_no_key_could_seal_come_back_with_their_private_space(tmp_path):
    assert _page(tmp_path, """
const one = page({ key: "gone" }), go = (id, from) => { one.space = id; one.fire("spacechange", { detail: { id, from } }); };
await rest(); go("shed", "home"); await rest();
one.ctx.keepWords("captureDraft", "osprey nest", true); await rest(); go("home", "shed"); await rest();
const outside = [one.ctx.keepWords.read("captureDraft") ?? null, atRest().includes("osprey")];
one.key = "open"; go("shed", "home"); await rest(); await rest();
say([outside, one.ctx.keepWords.read("captureDraft"), atRest().includes("captureDraft|space")])""", *WORDS) == [
        [None, False], "osprey nest", True]


def test_words_typed_after_the_last_seal_come_back_too(tmp_path):
    """An older part was stored, so the newer words were taken as stored with it and thrown away (review, 2026-12-22)."""
    for harm in ("one.noRoom = true;", "one.ctx.heldFilesKeep.seal = async () => null;"):
        assert _page(tmp_path, """
const one = page(), seen = [], go = (id, from) => { one.space = id; one.fire("spacechange", { detail: { id, from } }); };
one.ctx.document.addEventListener("words-back", (e) => seen.push(e.detail.text));
await rest(); go("shed", "home"); await rest();
one.ctx.keepWords("captureDraft", "osprey", true); await one.ctx.keepWords.settled(); const seal = one.ctx.heldFilesKeep.seal;
""" + harm + """
one.ctx.keepWords("captureDraft", "osprey nest", true); await one.ctx.keepWords.settled();
go("home", "shed"); await rest(); one.noRoom = false; one.ctx.heldFilesKeep.seal = seal;
go("shed", "home"); await rest();
say([seen, atRest().includes("osprey"), Object.keys(JSON.parse(stored.get("sealedWords")))])""", *WORDS) == [["osprey nest"], False, ["captureDraft|space"]]


def test_words_typed_while_a_private_space_is_being_left_are_sealed_in_it(tmp_path):
    """The page's last flush is at the flip itself, so its seal ends in the next space: still under the first one's lock."""
    assert _page(tmp_path, """
const one = page(), go = (id, from) => { one.space = id; one.fire("spacechange", { detail: { id, from } }); };
await rest(); go("shed", "home"); await rest();
one.ctx.keepWords("captureDraft", "osprey", true); await one.ctx.keepWords.settled();
one.ctx.keepWords("captureDraft", "osprey nest", true); go("home", "shed"); await rest();
const two = page(); await rest(); const outside = two.ctx.keepWords.read("captureDraft") ?? null;
two.space = "shed"; two.fire("spacechange"); await rest();
say([outside, two.ctx.keepWords.read("captureDraft"), Object.keys(JSON.parse(stored.get("sealedWords"))), atRest().includes("osprey")])""", *WORDS) == [
        None, "osprey nest", ["captureDraft|space"], False]
    swap = (JS_DIR / "space-swap.js").read_text(encoding="utf-8")
    flip = swap[swap.index("async function spaceFlip"):]
    assert flip.index('"spaceleave"') < flip.index("api.space = id"), "a key pressed during the wait is still in the box's timer"


def test_a_private_space_passed_through_does_not_hand_its_words_to_the_next(tmp_path):
    """The keys answered for the private space after it was left again, and its waiting words were offered there."""
    assert _page(tmp_path, """
const one = page(), seen = [], go = (id, from) => { one.space = id; one.fire("spacechange", { detail: { id, from } }); };
one.ctx.document.addEventListener("words-back", (e) => seen.push(one.space));
await rest(); go("shed", "home"); await rest(); const seal = one.ctx.heldFilesKeep.seal; one.ctx.heldFilesKeep.seal = async () => null;
one.ctx.keepWords("captureDraft", "osprey nest", true); await one.ctx.keepWords.settled(); go("home", "shed"); await rest(); one.ctx.heldFilesKeep.seal = seal;
one.ctx.heldFilesKeep.scope = async () => { const use = one.space === "shed" ? "space" : "vault"; await rest(); return use; };
go("shed", "home"); await null; go("home", "shed"); await rest(); await rest(); const passed = [...seen];
go("shed", "home"); await rest(); await rest();
say([passed, seen, one.ctx.keepWords.read("captureDraft")])""", *WORDS) == [[], ["shed"], "osprey nest"]


def test_a_window_never_removes_what_another_one_typed_on(tmp_path):
    assert _page(tmp_path, """
const one = page(); await rest();
one.ctx.keepWords("captureDraft", "osprey", true); await rest();
const two = page(); await rest();
two.ctx.keepWords("captureDraft", "osprey nest", true); await rest();
one.ctx.keepWords("captureDraft", "", false); await rest(); // saved in the first window
const three = page(); await rest(); const after = three.ctx.keepWords.read("captureDraft") ?? null;
for (const n of [1, 2, 3]) { two.ctx.keepWords("captureDraft", "b" + n, true); await rest(); three.ctx.keepWords("captureDraft", "c" + n, true); await rest(); }
const open = []; for (const sealed of Object.values(JSON.parse(stored.get("sealedWords")))) open.push(await one.ctx.heldFilesKeep.unseal(sealed));
say([after, open.sort()])""", *WORDS) == ["osprey nest", ["b3", "c3"]]


def test_a_picture_of_a_draft_that_is_not_open_is_kept(tmp_path):
    """The day-old sweep looked in the open drafts alone, so a picture in a sealed one was removed."""
    assert _page(tmp_path, """
const one = page(); one.space = "shed"; await rest();
one.keep("capture", [{ file: file(), key: "img-1" }]); one.ctx.keepWords("captureDraft", "see img-1", true); await rest();
for (const row of disk.values()) row.when -= 2 * 86400000;
const two = page(); await two.ctx.heldFilesKeep.restore(); await rest(); const kept = disk.size;
stored.delete("sealedWords"); const three = page(); await three.ctx.heldFilesKeep.restore(); await rest();
say([kept, disk.size])""", *WORDS) == [1, 0]


def test_a_draft_is_sealed_with_the_lock_of_the_space_it_was_typed_in(tmp_path):
    assert _page(tmp_path, """
const one = page(); await rest();
one.ctx.keepWords("captureDraft", "osprey nest", true); one.space = "shed"; one.fire("spacechange", { detail: { id: "shed", from: "home" } }); await rest();
say(Object.keys(JSON.parse(stored.get("sealedWords"))))""", *WORDS) == ["captureDraft|vault"]


def test_typing_before_the_old_draft_is_open_does_not_write_over_it(tmp_path):
    assert _page(tmp_path, """
const one = page(); await rest(); one.ctx.keepWords("captureDraft", "osprey nest", true); await rest();
const two = page(); two.ctx.document.addEventListener("words-back", (e) => e.preventDefault());
two.ctx.keepWords("captureDraft", "new words", true); await rest();
const both = Object.keys(JSON.parse(stored.get("sealedWords"))).sort();
two.ctx.keepWords("captureDraft", "", false); await rest(); // the new words are saved
const three = page(); await rest();
say([both, three.ctx.keepWords.read("captureDraft")])""", *WORDS) == [
        ["captureDraft|vault", "captureDraft|vault|1"], "osprey nest"]


def test_a_draft_whose_box_is_in_use_waits(tmp_path):
    assert _page(tmp_path, """
const one = page(); await rest(); one.ctx.keepWords("captureDraft", "osprey nest", true); await rest();
const two = page(); two.ctx.document.addEventListener("words-back", (e) => e.preventDefault()); await rest();
const held = two.ctx.keepWords.read("captureDraft") ?? null; two.ctx.keepWords("captureDraft", "", false); await rest();
stored.set("captureDraft", "shopping"); const three = page(); await rest(); const beside = three.ctx.keepWords.read("captureDraft") ?? null;
stored.delete("captureDraft"); const four = page(); await rest();
say([held, beside, four.ctx.keepWords.read("captureDraft")])""", *WORDS) == [None, None, "osprey nest"]


def test_after_the_vault_has_a_new_key_the_old_drafts_still_open(tmp_path):
    assert _page(tmp_path, """
const one = page(); await rest(); one.ctx.keepWords("captureDraft", "osprey nest", true); await rest();
const two = page(); two.keys = { vault: keyFor(7), older: [{ vault: keyFor(6), space: null }, { vault: keyFor(1), space: null }] }; await rest();
const back = two.ctx.keepWords.read("captureDraft"); two.ctx.keepWords("captureDraft", "osprey nests", true); await rest();
one.keys = two.keys; // a page still open with the old key asks again
say([back, await one.ctx.heldFilesKeep.unseal(JSON.parse(stored.get("sealedWords"))["captureDraft|vault"])])""", *WORDS) == [
        "osprey nest", "osprey nests"]


def test_everything_of_a_held_note_goes_to_the_space_it_was_written_in(tmp_path):
    """The words, its pictures, its files and its reminder: with any of the last three it went to the open space."""
    went = {"X-Workspace-ID": "barn", "X-Held-For": "*"}  # and each says it is a resend
    assert _page(tmp_path, """
const one = page(); one.space = "barn"; await rest(); one.gone = true;
await one.ctx.createNoteSafely({ content: "osprey nest" });
const row = JSON.parse(stored.get("noteOutbox")); row[0].held_reminder = { title: "look", due: "2026-12-24T09:00:00Z", recurring: "none" }; row[0].blobs = true;
stored.set("noteOutbox", JSON.stringify(row)); const told = [];
one.ctx.quickNoteFiles = { get: async () => ({ images: [1], files: [2] }), drop: async () => {}, upload: async (i, p, headers) => { told.push(headers); return {}; } };
one.ctx.uploadStagedFiles = async (id, files, headers) => { told.push(headers); }; one.ctx.stripStagedUrls = (t) => t;
one.gone = false; one.space = "home"; await one.ctx.flushNoteOutbox(); await rest();
say([told, one.sent.map((s) => [s[1], s[3]])])""", *OUTBOX) == [
        [went] * 2, [["/entries", went], ["/reminders", went]]]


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
        False, 0, [["POST", "/entries", "osprey nest", {"X-Workspace-ID": "shed", "X-Held-For": "*"}]], False]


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
