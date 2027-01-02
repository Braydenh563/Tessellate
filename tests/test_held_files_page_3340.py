"""A picture or file put into something not saved yet outlives the page (L-general-3340).

Measured in the browser before: one pasted picture and one attached PDF in Capture, both gone after a reload; one
picture in the chat box, gone; one pasted into Quick note with the server gone, nowhere and nothing said. The bytes
wait in IndexedDB now (held-files.js), sealed whenever the notebook has a password.
"""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")

#: A page as far as held-files.js reads one, and an IndexedDB that copies what it is given (structuredClone), so a
#: second "page" over the same `disk` sees what a reload would.
HARNESS = """
const vm = require("vm"), { File, Blob } = require("buffer");
const source = require("fs").readFileSync(process.argv[1], "utf8");
const disk = new Map(), stored = new Map();
function idb(broken) {
  const later = (r, name) => setImmediate(() => r[name]?.());
  return { open: () => {
    const r = {};
    if (broken()) { later(r, "onerror"); return r; }
    r.result = { createObjectStore() {}, close() {}, transaction: () => {
      const tx = {}; later(tx, "oncomplete");
      return Object.assign(tx, { objectStore: () => ({
        put: (row) => { disk.set(row.id, row); return {}; }, delete: (id) => { disk.delete(id); return {}; },
        getAll: (range) => ({ result: [...disk.values()].filter((row) => !range || (row.id >= range.lo && row.id <= range.hi)) }) }) });
    } };
    later(r, "onsuccess");
    return r;
  } };
}
const keyFor = (n) => Buffer.alloc(32, n).toString("base64");
const answers = { open: { needed: true, use: "vault", vault: keyFor(1), space: null }, off: { needed: false, use: null, vault: null, space: null }, shut: { needed: true, use: null, vault: null, space: null } };
function page({ key = "open", box = "", others = [] } = {}) {
  const state = { key, said: [], offered: [], box: { value: box, dispatchEvent() {} }, on: {}, sent: [], full: false };
  const chips = {};
  const ctx = {
    console, setTimeout, TypeError, crypto: globalThis.crypto, TextEncoder, TextDecoder, File, Blob, Uint8Array, atob, btoa, URL, FormData,
    Event: class { constructor(type) { this.type = type; } }, CustomEvent: class { constructor(type) { this.type = type; } },
    MutationObserver: class { observe() {} }, IDBKeyRange: { bound: (lo, hi) => ({ lo, hi }) }, indexedDB: idb(() => state.full),
    navigator: { locks: { request: () => new Promise(() => {}), query: async () => ({ held: others.map((name) => ({ name })) }) } },
    prefs: { has: (k) => stored.has(k), get: (k, d) => stored.get(k) ?? d, set: (k, v) => stored.set(k, v), remove: (k) => stored.delete(k) },
    spacesCache: [], activeSpaceId: () => "home", captureStagedImages: [], captureStagedFiles: [], attachedImages: [], attachedDocuments: [],
    isImageFile: (f) => f.type.startsWith("image/"), toast: (m) => state.said.push(m), toastAction: (m, label, run, more) => state.offered.push({ m, label, run, more }),
    onSurface: (name, run) => run(), noteSurfaceIfAny: () => null, mountNoteSurfaceNow: async () => null, renderCaptureFiles() {}, renderImageAttachments() {}, renderDocumentAttachments() {},
    apiJson: async () => { if (state.key === "gone") throw new TypeError("Failed to fetch"); if (state.key === "locked") throw Object.assign(new Error("Locked"), { status: 401 }); return answers[state.key]; },
    api: { upload: async (path, form) => { state.sent.push([path, form.get("file").name]); } },
    document: { getElementById: (id) => (id === "lock-overlay" ? { classList: { contains: () => !state.lockShown } } : id === "entry-content" ? state.box : null), addEventListener: (t, f) => { state.on[t] = f; }, dispatchEvent() {} },
  };
  ctx.$ = () => chips; ctx.window = ctx; ctx.addEventListener = (t, f) => { state.on[t] = f; };
  //: The Library's one way in (library-add-files.js), as far as a file already held is concerned.
  ctx.ensureModule = async () => true; ctx.addLibraryFiles = async (files) => { for (const one of files) await ctx.heldFilesKeep("uploads", one, async () => state.sent.push(["/media/upload", one.name])); };
  vm.createContext(ctx); vm.runInContext(source, ctx);
  return Object.assign(state, { ctx, keep: ctx.heldFilesKeep });
}
const rest = () => new Promise((ok) => setTimeout(ok, 120));
const file = (name = "secret plan.png", type = "image/png", bytes = "the bytes of it") => new File([bytes], name, { type, lastModified: 5 });
const say = (value) => process.stdout.write(JSON.stringify(value));
async function onDisk() { // everything written, as text
  let text = "";
  for (const row of disk.values()) {
    text += JSON.stringify(row, (k, v) => (v instanceof ArrayBuffer ? Buffer.from(v).toString("latin1") : v));
    if (row.data instanceof Blob) text += await row.data.text();
  }
  return text;
}
"""


def _page(script: str):
    source = JS_DIR / "held-files.js"
    out = subprocess.run(["node", "-e", HARNESS + "(async () => {" + script + "})();", str(source)], capture_output=True, text=True, timeout=60, check=False)
    assert out.returncode == 0, out.stderr[-2000:]
    return json.loads(out.stdout)


def test_what_capture_and_chat_held_is_back_after_a_reload_and_was_never_plain_on_the_disk():
    got = _page("""
const one = page(); await rest();
one.keep("capture", [{ key: "img-1", file: file() }, { file: file("report.pdf", "application/pdf") }]);
one.keep("chat", [{ key: "c1", file: file("chat.png") }]); await rest();
const text = await onDisk();
const two = page({ box: "words ![secret plan.png](staged:img-1)" }); await rest();
const image = two.ctx.captureStagedImages[0];
say([disk.size, ["secret", "report", "the bytes"].filter((w) => text.includes(w)), image.key, image.name, await image.file.text(),
  two.ctx.captureStagedFiles.map((f) => f.name), two.ctx.attachedImages.map((i) => i.name), two.box.value, two.said]);
""")
    assert got == [3, [], "img-1", "secret plan.png", "the bytes of it", ["report.pdf"], ["chat.png"], "words ![secret plan.png](staged:img-1)", []]


def test_a_file_taken_out_or_saved_leaves_nothing_behind_and_another_windows_stays():
    assert _page("""
const one = page(), other = page(); await rest();
other.keep("capture", [{ key: "img-9", file: file("other.png") }]);
one.keep("capture", [{ key: "img-1", file: file() }, { key: "img-2", file: file() }]); await rest();
one.keep("capture", [{ key: "img-2", file: file() }]); await rest();
const after = [...disk.keys()].sort();
one.keep("capture", []); await rest();
say([after, [...disk.keys()]]);
""") == [["capture:img-2", "capture:img-9"], ["capture:img-9"]]


def test_no_key_writes_nothing_says_so_once_and_writes_when_the_notebook_is_open():
    got = _page("""
const one = page({ key: "shut" }); await rest();
one.keep("capture", [{ key: "img-1", file: file() }]); await rest();
const before = disk.size;
one.on.online(); await rest();
one.key = "open"; one.on["server-back"](); await rest();
say([before, one.said.length, one.said[0], disk.size, (await onDisk()).includes("secret")]);
""")
    assert got[0] == 0 and got[1] == 1 and "only in this window" in got[2]
    assert got[3:] == [1, False]


def test_shutting_the_private_spaces_takes_the_keys_of_before_the_last_change_too():
    got = _page("""
answers.was = { needed: true, use: "space", vault: null, space: keyFor(2) };
answers.now = { needed: true, use: "space", vault: null, space: keyFor(3), older: [{ vault: null, space: keyFor(2) }] };
const one = page({ key: "was" }); await rest();
const sealed = await one.keep.seal("osprey nest", "space"), two = page({ key: "now" }); await rest();
const open = await two.keep.unseal(sealed);
two.key = "gone"; two.on["private-spaces-closed"](); await rest();
say([open, await two.keep.unseal(sealed)]);""")
    assert got == ["osprey nest", None]


def test_a_first_paste_with_the_server_gone_is_kept_sealed():
    assert _page("""
const one = page(); await rest(); one.key = "gone";
one.keep("quick", [{ key: "img-1", file: file() }]); await rest();
say([disk.size, (await onDisk()).includes("secret"), one.said]);
""") == [1, False, []]


def test_a_shut_key_leaves_the_file_and_its_line_until_it_is_open():
    assert _page("""
const one = page(); await rest();
one.keep("capture", [{ key: "img-1", file: file() }]); await rest();
const words = "![secret plan.png](staged:img-1)";
const two = page({ key: "shut", box: words }); await rest();
const shut = [two.box.value === words, two.ctx.captureStagedImages.length, disk.size];
two.key = "open"; two.on["typed-words-back"](); await rest();
say([shut, two.ctx.captureStagedImages.length]);
""") == [[True, 0, 1], 1]


def test_a_picture_really_gone_is_taken_out_of_the_words_and_named():
    got = _page("""
const one = page({ box: "before\\n![lost.png](staged:img-7)\\nafter" }); await rest();
say([one.box.value, one.said]);
""")
    assert got[0] == "before\nafter"
    assert len(got[1]) == 1 and "lost.png" in got[1][0]


def test_kept_before_a_password_was_set_is_sealed_when_it_comes_back():
    assert _page("""
const one = page({ key: "off" }); await rest();
one.keep("capture", [{ key: "img-1", file: file() }]); await rest();
const plain = (await onDisk()).includes("the bytes");
const two = page({ box: "![a](staged:img-1)" }); await rest();
say([plain, (await onDisk()).includes("the bytes"), two.ctx.captureStagedImages.length]);
""") == [True, False, 1]


def test_an_upload_cut_short_is_offered_after_the_reload_but_not_another_open_windows():
    got = _page("""
const one = page(); await rest();
one.keep("uploads", file("board.png"), () => new Promise(() => {})); await rest();
const row = [...disk.values()][0];
const beside = page({ others: ["held-files-" + row.by] }); await rest();
const two = page(); await rest();
const offer = two.offered[0];
await offer.run(); await rest();
say([beside.offered.length, two.offered.length, offer.m, offer.label, offer.more.also.label, two.sent, disk.size]);
""")
    assert got[0] == 0 and got[1] == 1 and "board.png" in got[2]
    assert got[3:] == ["Put in Library", "Discard", [["/media/upload", "board.png"]], 0]


def test_a_finished_or_refused_upload_is_let_go_and_an_unreached_one_is_kept():
    assert _page("""
const one = page(); await rest(); const left = [];
await one.keep("uploads", file(), async () => 1); await rest(); left.push(disk.size);
await one.keep("uploads", file(), async () => { throw Object.assign(new Error("Too big"), { status: 413 }); }).catch(() => {}); await rest(); left.push(disk.size);
await one.keep("uploads", file(), async () => { throw new TypeError("Failed to fetch"); }).catch(() => {}); await rest(); left.push(disk.size);
say(left);
""") == [0, 0, 1]


def test_the_outboxs_files_are_sealed_and_wait_for_their_key():
    assert _page("""
const one = page(); await rest();
const packed = await one.keep.pack({ images: [{ key: "a", file: file() }], files: [file("b.pdf", "application/pdf")] });
const text = JSON.stringify(packed, (k, v) => (v instanceof ArrayBuffer ? Buffer.from(v).toString("latin1") : v));
const back = await one.keep.unpack(packed);
one.key = "shut"; const shut = [await one.keep.unpack(packed), await one.keep.pack({ images: [], files: [file()] })];
const old = await one.keep.unpack({ images: [{ key: "a", file: file("old.png") }], files: [file("old.pdf")] });
say([text.includes("secret") || text.includes("the bytes"), back.images[0].file.name, back.files[0].name, shut, old.images[0].file.name, old.files[0].name]);
""") == [False, "secret plan.png", "b.pdf", [None, None], "old.png", "old.pdf"]


@pytest.mark.parametrize(
    ("name", "call"),
    [
        ("settings-wiring.js", 'heldFilesKeep("capture", '),
        ("capture-stage.js", 'heldFilesKeep("card", '),
        ("chat-attach.js", 'heldFilesKeep("chat", '),
        ("quick-note-files.js", 'heldFilesKeep("quick", '),
        ("attach-accept.js", 'heldFilesKeep("uploads", '),
        ("documents-md-actions.js", 'heldFilesKeep("uploads", '),
        ("whiteboard-instances.js", "heldFilesKeep.pack({ files: [kept.file] }"),
        ("palette.js", 'heldFilesKeep("agent", '),
        #: A lazy file: the page's own hand-back can be over before it loads, so it asks as well.
        ("palette.js", 'if (prefs.has("heldFilesWaiting")) ensureModule("heldFiles").then(agentFilesBack);'),
    ],
)
def test_every_box_that_takes_a_file_holds_it(name: str, call: str):
    assert call in (JS_DIR / name).read_text(encoding="utf-8")
