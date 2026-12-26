"""Source text: `api`, `lockNow.gone` and vault-unlock.js are lifted from the scripts and run in node with fakes; two real tabs and the heap were measured in a browser.

A lock this tab did not press leaves nothing readable in it, and loses no words (L-general-3171).

A lock in another tab, or a 401, covered the page and purged the panels it could name: 12 notes stayed in `allEntries`,
their words in the page, the typed words in their boxes. Now the typed words are sealed in this browser and the page is
loaded afresh (measured: 0 of the notes' words in the heap). What cannot be sealed waits in memory, and is said.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest
from tests._app_js import app_js_text

JS = Path(__file__).resolve().parent.parent / "frontend" / "js"
pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def _node(script: str) -> dict:
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr[-2000:]
    return json.loads(out.stdout)


def _cut(source: str, start: str, end: str) -> str:
    at = source.index(start)
    return source[at : source.index(end, at) + len(end)]


# --- who locks: a 401 -----------------------------------------------------------


def _asked(*, key: str = "old", now: str = "old", opened: bool = True, free: bool = False, silent: bool = True) -> dict:
    """One silent read answered 401. `now` is the key the browser holds by the time the answer is in."""
    body = _cut(app_js_text(), "async function api(path, options = {})", "\n}\n")
    over = _cut(app_js_text(), "lockNow.over = (key, loud) =>", "\n};\n")
    return _node(f"""
const said = [], sent = [];
let token = {json.dumps(key)}, lockedByHand = false, autoSessionOffered = {json.dumps(free)}, serverUnreachable = false;
const authToken = () => token, authHeaders = () => ({{ "X-Auth-Token": token }});
const refuseStagedUrls = () => {{}}, clearApiCache = () => {{}}, noteServerUp = () => {{}}, noteServerDown = () => {{}}, recordBrowserLog = () => {{}};
const showLockScreen = () => said.push("cover");
const lockNow = {{ open: {json.dumps(opened)}, gone: () => said.push("gone") }};
const fetch = async (path, options) => {{
  sent.push(options.headers["X-Auth-Token"]);
  const known = token === "new" && sent.length > 1;
  token = {json.dumps(now)};
  return {{ ok: known, status: known ? 200 : 401, headers: new Map(), json: async () => ({{}}), clone() {{ return this; }} }};
}};
{body}
{over}
api.epoch = 0; api.retries = 0;
api("/entries/changes", {{ silent: {json.dumps(silent)} }})
  .then(() => "ok", (e) => (e.isLockout ? "locked" : String(e))).then((end) => console.log(JSON.stringify({{ said, sent, end }})));
""")


def test_a_silent_poll_that_finds_the_session_over_locks_the_tab():
    """An idle session ends on the server; the poll is how a tab nobody is at learns of it."""
    assert _asked() == {"said": ["gone"], "sent": ["old"], "end": "locked"}


def test_a_key_changed_while_a_read_was_on_its_way_is_not_a_lock():
    """A new password, or an unlock in another tab: the read goes again with the key that is good now."""
    assert _asked(now="new") == {"said": [], "sent": ["old", "new"], "end": "ok"}


@pytest.mark.parametrize("silent, said", [(True, []), (False, ["cover"])])
def test_where_no_password_is_needed_a_lost_session_is_not_a_lock(silent, said):
    """This computer signs itself in: a silent read stays quiet, a press starts a new session, as before."""
    assert _asked(free=True, silent=silent)["said"] == said


def test_a_page_not_opened_yet_has_nothing_to_lock():
    assert _asked(opened=False, silent=False)["said"] == ["cover"]


# --- what the lock does ---------------------------------------------------------


def _gone(*, sealed: str = "true", recording: bool = False, cover: str = "hidden", mode: str = "", back: bool = False) -> dict:
    body = _cut(app_js_text(), "lockNow.gone = async function", "\n};\n")
    return _node(f"""
const said = [], store = {{ token: "t" }};
let lockedByHand = false, vaultOpen = true;
const pinHere = null, lockNow = {{ open: true }};
const overlay = {{ dataset: {{ mode: {json.dumps(mode)} }}, classList: {{ contains: () => {json.dumps(cover == "hidden")} }} }};
const $ = () => overlay;
const prefs = {{ remove: (key) => delete store[key] }};
const recordingLive = () => {json.dumps(recording)};
const typedWords = async (action) => {{
  said.push(action);
  if (action !== "leave") return;
  if ({json.dumps(back)}) setTimeout(() => (lockedByHand = false));
  await new Promise((r) => setTimeout(r, 5));
  return {sealed};
}};
const purgeLockedContent = () => said.push("purged"), showLockScreen = () => said.push("cover"), lockFieldForPin = () => {{}};
const ensureModule = async () => true, swapSpace = {{ forget: () => said.push("forgot") }};
{body}
lockNow.gone().then(() => new Promise((r) => setTimeout(r, 5)))
  .then(() => console.log(JSON.stringify({{ said, store, waits: lockNow.waits ?? null, vaultOpen }})));
""")


def test_the_words_are_sealed_before_the_cover_and_the_page_goes():
    got = _gone()
    assert got["said"] == ["leave", "cover", "purged", "afresh"]
    assert got["store"] == {} and got["vaultOpen"] is False and got["waits"] is False


@pytest.mark.parametrize("case", [{"sealed": "false"}, {"sealed": "Promise.reject(new Error('no script'))"}])
def test_words_that_could_not_be_sealed_keep_the_page_and_every_cache_goes(case):
    got = _gone(**case)
    assert got["said"] == ["leave", "cover", "purged", "forgot"] and got["waits"] is True


def test_a_recording_in_hand_keeps_the_page():
    got = _gone(recording=True)
    assert got["said"][-1] == "forgot" and got["waits"] is False


def test_an_unlock_while_the_words_were_being_sealed_is_not_undone():
    assert _gone(back=True)["said"] == ["leave", "cover"]


def test_the_lock_screen_already_up_is_left_and_a_password_prompt_is_not_one():
    assert _gone(cover="up")["said"] == []
    assert _gone(cover="up", mode="prompt")["said"] == ["leave", "cover", "purged", "afresh"]


# --- the words ------------------------------------------------------------------


def _tab(steps: str, *, key: bool = True) -> dict:
    """The real vault-unlock.js in a page with a few boxes; the seal is a stand-in no plain word survives."""
    source = (JS / "vault-unlock.js").read_text(encoding="utf-8")
    return _node(f"""
const box = (id, value = "") => ({{ id, value, type: "textarea", closest: () => null, matches: () => true, dispatchEvent() {{}} }});
const page = {{}}; for (const id of ["entry-content", "chat-input", "entry-private"]) page[id] = box(id);
const card = box("a-board-card");
const store = new Map(), tab = {{}}, puts = [], toasts = [];
let server = null, opens = true;
const window = globalThis;
globalThis.Event ||= class {{}}; globalThis.CustomEvent ||= class {{}};
const document = {{ activeElement: null, getElementById: (id) => page[id] || null, dispatchEvent() {{}} }};
const $ = (id) => page[id] || null;
const tabStorage = {{ getItem: (k) => tab[k] ?? null, setItem: (k, v) => (tab[k] = v), removeItem: (k) => delete tab[k] }};
Object.defineProperty(globalThis, "sessionStorage", {{ configurable: true, value: tabStorage }});
const prefs = {{
  get: (k, f = "") => store.get(k) ?? f, has: (k) => store.has(k), set: (k, v) => store.set(k, String(v)), remove: (k) => store.delete(k),
  json: (k, f = null) => (store.has(k) ? JSON.parse(store.get(k)) : f), setJSON: (k, v) => (store.set(k, JSON.stringify(v)), true),
}};
const shut = (text) => Buffer.from(text).toString("base64"), plain = (sealed) => Buffer.from(sealed.box, "base64").toString();
window.heldFilesKeep = {{
  sealer: () => ({json.dumps(key)} ? async (text) => ({{ scope: "vault", box: shut(text) }}) : null),
  unseal: async (sealed) => (opens ? plain(sealed) : null),
  onlyHere: () => false,
}};
const ensureModule = async () => true;
const toast = (text) => toasts.push(text);
const SPACE_ALL = "all", createNoteSafely = {{ lock: {{ sync() {{}} }} }};
const apiJson = async () => ({{ fields: server || {{}} }});
const api = async (path, options = {{}}) => {{
  if (options.method === "DELETE") server = null;
  if (options.method !== "PUT") return;
  const body = JSON.parse(options.body);
  puts.push(body);
  if (body.fields) server = body.fields;
}};
{source}
const readable = () => JSON.stringify([Object.fromEntries(store), tab, page, card]);
(async () => {{
  const out = {{}};
  {steps}
  const boxes = Object.fromEntries(Object.values(page).map((b) => [b.id, b.value]));
  console.log(JSON.stringify({{ ...out, page: boxes, tab: Object.keys(tab), kept: Object.fromEntries(store), puts, server, toasts }}));
}})();
""")


def test_typed_words_go_out_sealed_and_come_back():
    got = _tab("""
page["entry-content"].value = "kestrel half a note"; prefs.set("note-edit-draft", "kestrel edit");
out.sealed = await typedWords("leave");
out.locked = readable();
await typedWords("restore");
""")
    assert got["sealed"] is True
    assert "kestrel" not in got["locked"]
    assert got["page"]["entry-content"] == "kestrel half a note"
    assert got["kept"] == {"note-edit-draft": "kestrel edit"} and got["tab"] == []


def test_with_no_key_the_words_wait_in_memory_only():
    got = _tab("""
page["chat-input"].value = "kestrel question";
out.sealed = await typedWords("leave");
out.locked = readable();
await typedWords("restore");
""", key=False)
    assert got["sealed"] is False
    assert "kestrel" not in got["locked"] and got["tab"] == []
    assert got["page"]["chat-input"] == "kestrel question"


def test_nothing_typed_is_nothing_to_wait_for():
    assert _tab('out.sealed = await typedWords("leave");', key=False)["sealed"] is True


def test_a_box_no_list_names_comes_back_in_capture_marked_private():
    got = _tab("""
card.value = "kestrel card"; document.activeElement = card; page["entry-content"].value = "a note";
await typedWords("leave");
await typedWords("restore");
""")
    assert got["page"]["entry-content"] == "a note\n\nkestrel card"
    assert got["kept"]["captureDraftPrivate"] == "true"


def test_a_password_being_typed_is_never_kept():
    got = _tab("""
card.value = "hunter2"; card.type = "password"; document.activeElement = card;
await typedWords("leave");
""")
    assert got["tab"] == [] and got["kept"] == {}


def test_words_whose_lock_is_still_shut_wait_and_two_askers_put_them_back_once():
    got = _tab("""
page["entry-content"].value = "kestrel";
await typedWords("leave");
opens = false; await typedWords("restore"); out.shut = [page["entry-content"].value, Object.keys(tab)];
opens = true; await Promise.all([typedWords("restore"), typedWords("restore")]);
""")
    assert got["shut"] == ["", ["sealed-typed"]]
    assert got["page"]["entry-content"] == "kestrel" and len(got["toasts"]) == 1


def test_another_tabs_words_for_a_box_in_use_are_kept_for_later():
    """The Lock button's copy on the server is one for all tabs: words it could not put back were deleted."""
    got = _tab("""
server = { "entry-content": "the other tab's", "chat-input": "asked there" }; page["entry-content"].value = "typed here";
await typedWords("restore");
""")
    assert got["page"]["entry-content"] == "typed here" and got["page"]["chat-input"] == "asked there"
    assert got["server"] == {"entry-content": "the other tab's"}


def test_two_tabs_document_copies_are_joined_newest_first():
    got = _tab("""
prefs.set("doc-edit-drafts", JSON.stringify({ 1: { at: 5, content: "one" }, 2: { at: 1, content: "old" } }));
await typedWords("leave");
prefs.set("doc-edit-drafts", JSON.stringify({ 2: { at: 9, content: "new" } }));
await typedWords("restore");
""")
    kept = json.loads(got["kept"]["doc-edit-drafts"])
    assert {key: one["content"] for key, one in kept.items()} == {"1": "one", "2": "new"}


def test_the_fallback_names_every_list_the_heap_still_held():
    """Source text: the heap snapshot of the page that stays named these (the graph's own copy, the library's base list)."""
    swap = (JS / "space-swap.js").read_text(encoding="utf-8")
    table = swap[swap.index("const SPACE_SCOPED") : swap.index("const SPACE_PANES")]
    for name in ("libraryBaseItems", "librarySignature", "graphNodesRef", "gcTab", "graphSearch", "fullNodes", "gcLabelWidth"):
        assert name in table
