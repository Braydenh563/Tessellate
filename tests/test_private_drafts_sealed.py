"""Source text: the draft code runs in node with its page stubbed; the round trip was measured in a browser.
An unsaved edit of a private note or document never rests in the browser in plain text (audit 1222, a2).

Measured before the fix: two seconds into editing a private note, localStorage's `note-edit-draft` held its whole
text, and so did `doc-edit-drafts` for a private document; the note itself is sealed on disk. The browser keeps a
marker with the id now and the server seals the words (`held`, /kept-words) until the edit is saved or dropped.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest
from tests.test_doc_edit_kept import KEPT_PARTS
from tests._app_js import frontend_text

JS = Path(__file__).resolve().parent.parent / "frontend" / "js"
needs_node = pytest.mark.skipif(not shutil.which("node"), reason="needs node")
WORDS = "zqxdraft the lock code is 2210"


@pytest.fixture
def key():
    from tessellate.core import crypto, vault

    vault.set_key(crypto.new_dek())
    yield vault
    vault.close()


def _held(client, **headers) -> dict:
    return client.get("/kept-words", headers=headers).json()["held"]


def _note_four(client) -> None:
    for text in "abcd":
        client.post("/entries", json={"content": f"note {text}"})
    assert client.get("/entries/4").status_code == 200


def test_a_held_draft_is_sealed_on_disk_and_outlives_a_lock_and_its_unlock(client, key):
    from tessellate.core import deps

    path = deps.get_config().data_dir / "kept-words.enc"
    _note_four(client)
    held = client.put("/kept-words", json={"held": {"note:4": WORDS}})
    assert held.status_code == 200
    assert b"zqxdraft" not in path.read_bytes()
    #: A lock's own set of fields replaces the last one and leaves the draft; so does the unlock that hands it back.
    client.put("/kept-words", json={"fields": {"question": "who is?"}})
    assert client.get("/kept-words").json()["fields"] == {"question": "who is?"}
    client.delete("/kept-words")
    left = client.get("/kept-words").json()
    assert (left["fields"], left["held"]) == ({}, {"note:4": WORDS})
    #: Saved or dropped, it goes, and the file with it.
    client.put("/kept-words", json={"held": {"note:4": ""}})
    assert _held(client) == {} and not path.exists()


def test_without_the_key_a_draft_is_neither_taken_nor_told(client, key):
    _note_four(client)
    client.put("/kept-words", json={"held": {"note:4": WORDS}})
    dek = key.key()
    key.close()
    refused = client.put("/kept-words", json={"held": {"note:5": WORDS}})
    assert refused.status_code == 409 and _held(client) == {}
    key.set_key(dek)
    assert _held(client) == {"note:4": WORDS}


def test_a_draft_from_a_private_space_waits_for_the_spaces_own_lock(client, key, monkeypatch):
    from tessellate.core import spacelock

    monkeypatch.setattr(spacelock, "opened", lambda token: token == "open")
    space = client.post("/spaces", json={"name": "Den"}).json()["id"]
    made = client.put(f"/spaces/{space}/private", json={"private": True}, headers={"X-Auth-Token": "open"})
    assert made.status_code == 200, made.text
    here = {"X-Auth-Token": "open", "X-Workspace-ID": space}
    client.put("/kept-words", json={"held": {"document:new": WORDS}}, headers=here)
    assert _held(client) == {}
    assert _held(client, **{"X-Auth-Token": "open"}) == {"document:new": WORDS}
    #: A row the lock hides (or one that is gone) is taken for one inside.
    client.put("/kept-words", json={"held": {"document:99": WORDS}}, headers={"X-Workspace-ID": "all"})
    assert _held(client) == {} and "document:99" in _held(client, **{"X-Auth-Token": "open"})


def _den(client, monkeypatch) -> dict:
    from tessellate.core import spacelock

    monkeypatch.setattr(spacelock, "opened", lambda token: token == "open")
    space = client.post("/spaces", json={"name": "Den"}).json()["id"]
    answer = client.put(f"/spaces/{space}/private", json={"private": True}, headers={"X-Auth-Token": "open"})
    assert answer.status_code == 200
    return {"X-Auth-Token": "open", "X-Workspace-ID": space}


def test_a_locks_words_from_a_private_space_wait_for_it(client, key, monkeypatch):
    """The set a lock takes in a private space went back into whatever space the app's own unlock opened."""
    here = _den(client, monkeypatch)
    client.put("/kept-words", json={"fields": {"question": WORDS}, "add": True}, headers=here)
    client.put("/kept-words", json={"fields": {"question": "ordinary"}, "add": True})
    seen = client.get("/kept-words").json()
    assert (seen["fields"], seen["more"]) == ({"question": "ordinary"}, [])
    #: What was not shown is not the page's to let go, whether it writes its own set or clears them all.
    client.put("/kept-words", json={"fields": {"question": "ordinary still"}})
    client.delete("/kept-words")
    kept = client.get("/kept-words", headers=here).json()
    assert kept["fields"]["question"] == WORDS and kept["fields"]["@space"] and kept["more"] == []
    client.delete("/kept-words", headers=here)
    assert client.get("/kept-words", headers=here).json()["fields"] == {}


def test_a_desk_written_in_a_private_space_waits_for_it(client, key, monkeypatch):
    """Its words quote nothing private, so the server could not know: the page says it."""
    open_ = {"X-Auth-Token": _den(client, monkeypatch)["X-Auth-Token"]}
    client.put("/kept-words", json={"held": {"desk:draft": json.dumps({"text": WORDS, "space": True})}}, headers=open_)
    assert _held(client) == {} and WORDS in str(_held(client, **open_))


PAGE = """
const store = {}, sent = [], toasts = [], held = HELD;
const clone = (v) => JSON.parse(JSON.stringify(v));
const prefs = {
  setJSON: (k, v) => { store[k] = JSON.stringify(v); }, remove: (k) => { delete store[k]; }, has: (k) => k in store,
  json: (k, fallback) => { try { const v = JSON.parse(store[k]); return v && typeof v === "object" ? v : fallback; } catch { return fallback; } },
};
async function holdDraft(key, text) { sent.push([key, text]); if (text) held[key] = text; else delete held[key]; return true; }
async function heldDraft(key) { return held[key] ? JSON.parse(held[key]) : null; }
const lockForDraft = () => "vault";
const toastAction = (message, label) => toasts.push([message, label]);
"""


def _node(script: str) -> dict:
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout.strip().splitlines()[-1])


def _function(source: str, head: str) -> str:
    start = source.index(head)
    if head.startswith("const "):  # a one-line helper
        return source[start : source.index("\n", start) + 1]
    return source[start : source.index("\n}\n", start) + 3]


def _notes(steps: str, held: dict | None = None, note: dict | None = None) -> dict:
    source = frontend_text("note-edit-kept.js")
    heads = ("function keepNoteEditLocally(draft, now", "function forgetNoteEditLocally() {", "const keptName = ", "const keptLabel = ", "async function offerKeptNoteEdit() {")
    return _node(
        PAGE.replace("HELD", json.dumps(held or {}))
        + 'const NOTE_EDIT_KEPT = "note-edit-draft", keptEdit = { awaitsUnlock: false, timer: 0 };\n'
        + f"const NOTE = {json.dumps(note or {'id': 4, 'content': 'old', 'is_private': True})};\n"
        + "const appState = { get: () => null }, apiJson = async () => NOTE, withTitle = (text) => text;\n"
        + "\n".join(_function(source, head) for head in heads)
        + f"\n(async () => {{ {steps}\nconsole.log(JSON.stringify({{ store, sent, toasts }})); }})();"
    )


DRAFT = {"id": 4, "title": "", "content": WORDS, "tags": "", "category": ""}


@needs_node
def test_a_private_notes_draft_leaves_only_its_id_in_the_browser():
    got = _notes(f"await keepNoteEditLocally({{ ...{json.dumps(DRAFT)}, private: true }}, true);")
    assert json.loads(got["store"]["note-edit-draft"]) == {"id": 4, "sealed": True}
    assert got["sent"][0][0] == "note:4" and WORDS in got["sent"][0][1]


@needs_node
def test_an_ordinary_notes_draft_stays_where_it_was():
    got = _notes(f"keepNoteEditLocally({json.dumps(DRAFT)});")
    assert WORDS in got["store"]["note-edit-draft"] and got["sent"] == []


@needs_node
def test_a_sealed_draft_is_offered_back_and_let_go_with_its_edit():
    got = _notes(
        'store["note-edit-draft"] = JSON.stringify({ id: 4, sealed: true }); await offerKeptNoteEdit();',
        held={"note:4": json.dumps({**DRAFT, "private": True})},
    )
    assert got["toasts"] == [["Your unsaved changes to “a private note” were kept.", "Open them"]]
    got = _notes('store["note-edit-draft"] = JSON.stringify({ id: 4, sealed: true }); forgetNoteEditLocally();')
    assert got["store"] == {} and got["sent"] == [["note:4", ""]]


@needs_node
def test_a_plain_copy_from_before_is_sealed_when_the_page_opens():
    got = _notes(f'store["note-edit-draft"] = JSON.stringify({json.dumps(DRAFT)}); await offerKeptNoteEdit(); await 0;')
    assert "zqxdraft" not in json.dumps(got["store"])
    assert WORDS in got["sent"][0][1]


def _docs(steps: str, held: dict | None = None, private: bool = True) -> dict:
    source = frontend_text("documents-kept.js")
    heads = ("function docKeptDrafts() {", "function docThisWindow() {", "function adoptKeptDocEdit(place) {", "function docStoreDrafts(", "function keepDocEditLocally() {", "function forgetDocEditLocally(id, landed) {", "function offerKeptDocEdit(doc) {", "async function offerHeldDocEdit(doc, place) {", *KEPT_PARTS)
    doc = {"id": 7, "title": "Plan", "content": "old", "content_hash": "h", "is_private": private}
    return _node(
        PAGE.replace("HELD", json.dumps(held or {}))
        + f"""
const DOC_EDIT_KEPT = "doc-edit-drafts", DOC_KEPT_MAX = 5, DOC_KEPT_DAYS = 14;
let currentDoc = {json.dumps(doc)}, docDirty = true;
const shown = {{ value: "Plan", matches: () => false }}, $ = () => shown, clipText = (t) => t;
const docText = () => {json.dumps(WORDS)}, docSaveQueue = {{}}, docTypeState = {{}}, put = [];
const docSurface = () => ({{}}), docReplaceRange = (_b, _f, _t, text) => put.push(text), docEolApply = (text) => text, markDocDirty = () => {{}};
const spacesCache = [{{ id: "den", is_private: {json.dumps(private)} }}], activeSpaceId = () => "den";
"""
        + "\n".join(_function(source, head) for head in heads)
        + f"\n(async () => {{ {steps}\nconsole.log(JSON.stringify({{ store, sent, toasts, put }})); }})();"
    )


@needs_node
@pytest.mark.parametrize("fresh", ["", "currentDoc = null;"])
def test_a_private_documents_copy_leaves_no_words_in_the_browser(fresh):
    """The open document, and one typed in a private space and not made yet."""
    got = _docs(f"{fresh} keepDocEditLocally();")
    kept = json.loads(got["store"]["doc-edit-drafts"])
    assert "zqxdraft" not in json.dumps(got["store"]) and "Plan" not in json.dumps(got["store"])
    (ident, mark), = kept.items()
    assert mark["sealed"] is True and got["sent"][0][0] == f"document:{ident}" and WORDS in got["sent"][0][1]


@needs_node
def test_a_sealed_document_copy_comes_back_into_the_editor_and_goes_with_the_save():
    kept = json.dumps({"id": 7, "title": "Plan", "content": WORDS, "base": "h", "private": True})
    mark = 'prefs.setJSON(DOC_EDIT_KEPT, { 7: { id: 7, at: Date.now(), private: true, sealed: true } }); docDirty = false;'
    got = _docs(f"{mark} await offerKeptDocEdit(currentDoc);", held={"document:7": kept})
    assert got["put"] == [WORDS]
    got = _docs(f"{mark} forgetDocEditLocally(7);", held={"document:7": kept})
    assert got["store"] == {} and got["sent"] == [["document:7", ""]]


@needs_node
def test_an_ordinary_documents_copy_stays_where_it_was():
    got = _docs("keepDocEditLocally();", private=False)
    assert WORDS in got["store"]["doc-edit-drafts"] and got["sent"] == []


def _away(steps: str, on: str = "home", private_key: bool = True) -> dict:
    """The server side of the drafts gone and back (L-whiteboard-10100): the real `holdDraft` and `heldDraft`, over a
    server that answers when `up`, and a seal that names its lock and hides the words."""
    source = frontend_text("note-edit-kept.js")
    start, end = source.index("async function holdDraft("), source.index("function keepNoteEditLocally(")
    return _node(
        """
const store = {}, toasts = [], held = {}, on = {}, SPACE_ALL = "all";
let up = false, privateKey = """ + json.dumps(private_key) + """;
const prefs = {
  setJSON: (k, v) => { store[k] = JSON.stringify(v); return true; }, remove: (k) => { delete store[k]; }, has: (k) => k in store,
  json: (k, fallback) => JSON.parse(store[k] ?? "null") ?? fallback,
};
const NOTE_EDIT_KEPT = "note-edit-draft", rows = new Map(), offerKeptNoteEdit = () => {};
const spacesCache = [{ id: "home", is_private: false }, { id: "den", is_private: true }];
let activeSpaceId = () => """ + json.dumps(on) + """;
const allEntries = [{ id: 21, workspace_id: "home" }, { id: 22, workspace_id: "den" }];
const gone = () => { if (!up) throw new TypeError("Failed to fetch"); };
const api = async (path, init) => {
  gone();
  const { held: asked, again } = JSON.parse(init.body);
  const newer = (key, text) => again && JSON.parse(held[key] || "{}").at > JSON.parse(text).at;
  for (const [key, text] of Object.entries(asked).filter(([key, text]) => !newer(key, text))) if (text) held[key] = text; else delete held[key];
  return { ok: true, json: async () => ({ kept: 0 }) };
};
let apiJson = async () => (gone(), { held });
const ensureModule = async () => true, toast = (text) => toasts.push(text);
const heldFilesKeep = {
  seal: async (text, lock) => (lock === "space" && !privateKey ? null : { scope: lock, box: Buffer.from(text).toString("base64") }),
  rows: { read: async () => [...rows.values()], write: async (put, gone = []) => {
    for (const id of gone) rows.delete(id);
    for (const row of put) rows.set(row.id, row);
  } },
  unseal: async ({ scope, box }) => (scope === "space" && !privateKey ? null : Buffer.from(box, "base64").toString()),
};
const document = { addEventListener: (type, run) => { on[type] = run; } }, window = { addEventListener() {} };
const words = (content, at) => JSON.stringify({ content, at });
const onDisk = () => JSON.stringify([store, [...rows.values()]]), scopeOf = (key) => rows.get(`draft:${key}`).sealed.scope;
"""
        + source[start:end]
        + f"\n(async () => {{ {steps} }})();"
    )


@needs_node
def test_a_private_draft_typed_with_the_server_gone_is_sealed_here_and_handed_over_when_it_is_back():
    got = _away(f"""
const took = await holdDraft("note:4", words({json.dumps(WORDS)}, 5));
const rest = onDisk(), scope = scopeOf("note:4"), back = await heldDraft("note:4");
up = true; await on["server-back"]();
console.log(JSON.stringify([Boolean(took), rest.includes("zqxdraft"), scope, back.content, rows.size, store, JSON.parse(held["note:4"]).content, toasts]));""")
    assert got == [True, False, "vault", WORDS, 0, {"note-edit-draft": '{"id":4,"sealed":true}'}, WORDS, []]


@needs_node
@pytest.mark.parametrize(("on", "lock"), [("home", "vault"), ("den", "space"), ("all", "space")])
def test_it_rests_under_its_own_spaces_key(on, lock):
    assert _away('await holdDraft("document:7", words("x", 1)); console.log(JSON.stringify(scopeOf("document:7")));', on) == lock


@needs_node
def test_an_ordinary_notes_draft_typed_in_all_is_kept_while_the_private_spaces_are_shut():
    """It asked for the private spaces' key, which was not there, and was kept nowhere (the read of 2026-12-27)."""
    got = _away("""
const took = [await holdDraft("note:21", words("mine", 1)), await holdDraft("note:22", words("private", 1))];
console.log(JSON.stringify([took.map(Boolean), [...rows.values()].map((row) => [row.key, row.sealed.scope])]));""", "all", False)
    assert got == [[True, False], [["note:21", "vault"]]]


@needs_node
def test_a_private_spaces_draft_keeps_its_lock_after_the_space_is_left():
    """Handed over in vain from another space, it was sealed again under that space's key."""
    got = _away("""
await holdDraft("note:9", words("private", 1)); activeSpaceId = () => "home";
let asked = 0; apiJson = async () => (asked++, { held }); await on["server-back"]();
console.log(JSON.stringify([asked, scopeOf("note:9"), rows.size]));""", "den")
    assert got == [1, "space", 1]


@needs_node
def test_words_typed_while_the_older_ones_are_handed_over_win():
    got = _away("""
await holdDraft("note:21", words("older", 1)); up = true;
const plain = apiJson; let first = true;
apiJson = async () => { const seen = await plain(); if (first) { first = false; await holdDraft("note:21", words("newer", 9)); } return { held: {} }; };
await on["server-back"]();
const typedOn = [JSON.parse(held["note:21"]).content, rows.size];
//: From another window, straight to the server and into this browser, as the older ones are on their way.
up = false; await holdDraft("note:22", words("older", 1)); up = true; first = true;
apiJson = async () => { held["note:22"] = words("newer", 9); rows.set("draft:note:22", { ...rows.get("draft:note:22"), when: Date.now() + 50 }); return { held: {} }; };
await on["server-back"]();
console.log(JSON.stringify([typedOn, JSON.parse(held["note:22"]).content, rows.size]));""")
    assert got == [["newer", 0], "newer", 1]


def test_a_draft_handed_over_late_is_not_taken_over_a_newer_one(client, key):
    _note_four(client)
    say = lambda words, at, **more: client.put("/kept-words", json={"held": {"note:4": json.dumps({"content": words, "at": at})}, **more})  # noqa: E731
    say("newer", 9)
    say("older", 5, again=True)
    assert json.loads(_held(client)["note:4"])["content"] == "newer"
    say("newest", 12, again=True)
    assert json.loads(_held(client)["note:4"])["content"] == "newest"
    say("typed on a device whose clock is behind", 3)
    assert "behind" in _held(client)["note:4"]


@needs_node
def test_what_cannot_be_sealed_is_never_written_and_is_said_once():
    got = _away("""
const took = [await holdDraft("note:4", words("x", 1)), await holdDraft("note:4", words("xy", 2))];
console.log(JSON.stringify([took, rows.size, toasts.length, toasts[0].includes("don't close or reload")]));""", "den", False)
    assert got == [[False, False], 0, 1, True]


@needs_node
def test_words_kept_here_never_go_over_newer_ones_and_stay_while_their_key_is_shut():
    got = _away("""
await holdDraft("note:4", words("older", 5)); held["note:4"] = words("newer elsewhere", 9);
await holdDraft("note:6", words("mine", 9)); held["note:6"] = words("before", 2);
privateKey = false; up = true; await on["server-back"]();
const shut = [[...rows.values()].map((row) => row.key), await heldDraft("note:8") === null];
privateKey = true; const seen = [(await heldDraft("note:4")).content, (await heldDraft("note:6")).content];
await on["private-spaces-open"]();
console.log(JSON.stringify([shut, seen, rows.size, Object.values(held).map((one) => JSON.parse(one).content)]));""", "den")
    assert got == [[["note:4", "note:6"], True], ["newer elsewhere", "mine"], 0, ["newer elsewhere", "mine"]]


@needs_node
def test_a_document_kept_nowhere_is_marked_so_leaving_it_asks():
    got = _docs("holdDraft = async () => false; keepDocEditLocally(); await 0; await 0;")
    assert json.loads(got["store"]["doc-edit-drafts"])["7"]["lost"] is True
