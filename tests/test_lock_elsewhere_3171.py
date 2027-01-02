"""Source text: `api`, `lockNow.gone` and vault-unlock.js are lifted from the scripts and run in node with fakes; two real tabs and the heap were measured in a browser.

A lock this tab did not press leaves nothing readable in it, and loses no words (L-general-3171).

A lock in another tab, or a 401, covered the page and purged the panels it could name: 12 notes stayed in `allEntries`,
their words in the page, the typed words in their boxes. Now the typed words are sealed in this browser and the page is
loaded afresh (measured: 0 of the notes' words in the heap). What cannot be sealed waits in memory, and is said.
"""

from __future__ import annotations

import json
import re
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
const lowDisk = {{ heard: () => {{}} }};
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


def _gone(*, sealed: str = "true", recording: bool = False, cover: str = "hidden", mode: str = "", back: bool = False, restoring: bool = False) -> dict:
    body = _cut(app_js_text(), "lockNow.gone = async function", "\n};\n")
    return _node(f"""
const said = [], store = {{ token: "t" }};
let lockedByHand = false, vaultOpen = true;
const pinHere = null, lockNow = {{ open: true, restoring: {json.dumps(restoring)} }};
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


def test_this_tabs_own_restore_is_not_a_lock():
    """A restore ends every session and says what it did before reloading: a poll's 401 took the page first."""
    assert _gone(restoring=True)["said"] == []
    restore = _cut(app_js_text(), "lockNow.restore = ", "\n};\n")
    got = _node(f"""
const lockNow = {{}};
{restore}
lockNow.restore(async () => 1).then(async () => {{
  const after = lockNow.restoring;
  await lockNow.restore(async () => {{ throw new Error("no"); }}).catch(() => {{}});
  console.log(JSON.stringify({{ after, failed: lockNow.restoring }}));
}});
""")
    #: Held until the caller's reload; let go when the restore was refused, so a real lock still locks.
    assert got == {"after": True, "failed": False}
    for name in ("settings-controls-data.js", "settings-backups.js"):
        source = (Path(__file__).resolve().parents[1] / "frontend/js" / name).read_text(encoding="utf-8")
        assert re.search(r"lockNow\.restore\(.*/backups/(bundle/)?restore", source), name


def test_the_lock_screen_already_up_is_left_and_a_password_prompt_is_not_one():
    assert _gone(cover="up")["said"] == []
    assert _gone(cover="up", mode="prompt")["said"] == ["leave", "cover", "purged", "afresh"]


# --- the words ------------------------------------------------------------------


def _tab(steps: str, *, key: bool = True) -> dict:
    """The real vault-unlock.js in a page with a few boxes; the seal is a stand-in no plain word survives."""
    source = (JS / "vault-unlock.js").read_text(encoding="utf-8")
    return _node(f"""
const box = (id, value = "") => ({{ id, value, type: "textarea", getAttribute: () => id, focus() {{}}, matches: () => true, dispatchEvent() {{}},
  closest: (sel) => (sel === ".tab-page" && id !== "a-board-card" ? {{ id: "tab-notes" }} : null) }});
const page = {{}}; for (const id of ["entry-content", "chat-input", "entry-private"]) page[id] = box(id);
const card = box("a-board-card"), menu = [], shutNow = {{}};
let scope = "vault", refuse = false; // the lock of the space open now; whether the server refuses a write
const openMenuAtPoint = (items) => menu.push(...items), switchTab = async () => {{}};
const store = new Map(), tab = {{}}, tabStorage = tab, puts = [], toasts = [];
let server = null, serverHeld = {{}}, opens = true, keyed = {json.dumps(key)};
const window = globalThis;
globalThis.Event ||= class {{}}; globalThis.CustomEvent ||= class {{}};
const spacesCache = [{{ id: "shed", is_private: true }}, {{ id: "barn", is_private: true }}], heard = {{}};
let inside = "shed"; // which private space is open, when the lock of the space open now is theirs
const activeSpaceId = () => (scope === "space" ? inside : "default");
const document = {{ activeElement: null, getElementById: (id) => page[id] || null, dispatchEvent() {{}},
  addEventListener: (name, work) => (heard[name] = work) }};
const $ = (id) => page[id] || null;
for (const [name, value] of Object.entries({{ getItem: (k) => tab[k] ?? null, setItem: (k, v) => (tab[k] = v), removeItem: (k) => delete tab[k] }})) {{
  Object.defineProperty(tab, name, {{ value, writable: true }}); // as in a browser, not among its keys
}}
Object.defineProperty(globalThis, "sessionStorage", {{ configurable: true, value: tabStorage }});
const prefs = {{
  get: (k, f = "") => store.get(k) ?? f, has: (k) => store.has(k), set: (k, v) => store.set(k, String(v)), remove: (k) => store.delete(k),
  json: (k, f = null) => (store.has(k) ? JSON.parse(store.get(k)) : f), setJSON: (k, v) => (store.set(k, JSON.stringify(v)), true),
}};
const shut = (text) => Buffer.from(text).toString("base64"), plain = (sealed) => Buffer.from(sealed.box, "base64").toString();
window.heldFilesKeep = {{
  sealer: (use) => (keyed ? async (text) => ({{ scope: use || scope, box: shut(text) }}) : null),
  here: () => scope,
  unseal: async (sealed) => (opens && !shutNow[sealed.scope] ? plain(sealed) : null),
  onlyHere: () => false,
}};
const ensureModule = async () => true;
const toast = (text) => toasts.push(text);
const SPACE_ALL = "all", createNoteSafely = {{ lock: {{ sync() {{}} }} }};
let apiJson = async (path, options) => (options.method ? api(path, options) : {{ fields: server || {{}}, held: serverHeld }});
let api = async (path, options = {{}}) => {{
  if (options.method === "DELETE") server = null;
  if (options.method !== "PUT") return;
  if (refuse) throw new Error("not answering");
  const body = JSON.parse(options.body);
  puts.push(body);
  if (body.fields) server = body.fields;
}};
{source}
const sealedNow = () => [...JSON.parse(tab["sealed-typed"] || "[]"), ...prefs.json("sealedKept", [])].map((one) => [one.scope, JSON.parse(plain(one))]);
const press = async (words) => {{ menu.length = 0; await typedWords("open"); await menu.find((row) => row.label.includes(words)).run(); }};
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


HELD_ANSWER = """
page["question"] = box("question", "kestrel?");
await typedWords("leave");
let answer; const ask = apiJson;
apiJson = (path, options) => new Promise((done) => (answer = () => done(ask(path, options))));
const back = typedWords("restore");
while (!answer) await new Promise((r) => setTimeout(r));
"""


@pytest.mark.parametrize("again", ["leave", "keep", "afresh"])
def test_a_lock_while_the_words_are_on_their_way_back_keeps_the_seal(again):
    """They went into the boxes behind the lock screen and their seal was deleted: the page was then loaded afresh."""
    got = _tab(f"""
let reloads = 0; globalThis.location = {{ reload: () => (reloads += 1) }}; page["lock-password"] = box("lock-password");
{HELD_ANSWER}
const locking = typedWords("{again}");
apiJson = ask; answer(); await locking; await back;
out.locked = readable(); out.sealed = sealedNow();
""")
    assert "kestrel" not in got["locked"] and got["sealed"] == [["vault", {"question": "kestrel?"}]]


def test_a_lock_while_a_private_edit_is_handed_to_the_server_keeps_the_seal():
    got = _tab("""
document.dispatchEvent = () => api.heldAway && (api.heldAway["note:5"] = JSON.stringify({ at: 9, content: "kestrel edit" }));
page["question"] = box("question", "kestrel?");
await typedWords("leave");
document.dispatchEvent = () => {};
let answer; const send = api; api = (path, options) => new Promise((done) => (answer = () => done(send(path, options))));
const back = typedWords("restore");
while (!answer) await new Promise((r) => setTimeout(r));
const locking = typedWords("leave"); api = send; answer(); await locking; await back;
out.locked = readable(); out.sealed = sealedNow();
await typedWords("restore");
""")
    assert "kestrel" not in got["locked"]
    assert "kestrel?" in json.dumps(got["sealed"]) and "kestrel edit" in json.dumps(got["sealed"])
    assert got["page"]["question"] == "kestrel?" and got["tab"] == []


def test_after_that_lock_the_next_unlock_brings_them_back_without_a_new_page():
    got = _tab(f"""
{HELD_ANSWER}
await typedWords("leave");
apiJson = ask; const second = typedWords("restore"); answer(); await back; await second;
""")
    assert got["page"]["question"] == "kestrel?" and got["tab"] == []


def test_an_unlock_while_the_words_are_being_sealed_waits_for_the_seal():
    got = _tab("""
page["question"] = box("question", "kestrel?");
const seal = window.heldFilesKeep.sealer; let sealed;
window.heldFilesKeep.sealer = (use) => async (text) => (await new Promise((r) => (sealed = r)), seal(use)(text));
const leaving = typedWords("leave"), back = typedWords("restore");
setTimeout(() => sealed(), 5); await leaving; await back;
""")
    assert got["page"]["question"] == "kestrel?" and got["tab"] == []


@pytest.mark.parametrize("gone", ["key", "server"])
def test_words_whose_key_or_server_did_not_answer_are_asked_for_again(gone):
    got = _tab(f"""
const waits = [], later = globalThis.setTimeout; globalThis.setTimeout = (run, ms) => (waits.push([ms, run]), 0);
const ask = apiJson; let busy = true;
if ("{gone}" === "key") {{
  page["entry-content"].value = "kestrel"; await typedWords("leave"); opens = keyed = false;
}} else {{
  server = {{ "entry-content": "kestrel" }};
  apiJson = async (path, options) => {{ if (busy) throw Object.assign(new Error("busy"), {{ status: 503 }}); return ask(path, options); }};
}}
await typedWords("restore"); out.first = page["entry-content"].value; out.waits = waits.map(([ms]) => ms);
opens = keyed = true; busy = false; waits[0][1](); await new Promise((r) => later(r, 5));
""")
    assert got["first"] == "" and got["waits"] == [2000]
    assert got["page"]["entry-content"] == "kestrel" and got["tab"] == []


def test_a_key_that_never_comes_is_said_and_asked_for_no_more():
    got = _tab("""
const waits = []; globalThis.setTimeout = (run, ms) => (waits.push([ms, run]), 0);
page["entry-content"].value = "kestrel"; await typedWords("leave"); opens = keyed = false;
await typedWords("restore");
for (let n = 0; n < waits.length && n < 20; n += 1) { waits[n][1](); await typedWords("restore").catch(() => {}); }
out.count = waits.length; out.sealed = sealedNow().length;
""")
    assert got["count"] <= 6 and got["sealed"] == 1
    assert [text for text in got["toasts"] if "still sealed" in text]


def test_another_tabs_words_for_a_box_in_use_are_kept_for_later():
    """The Lock button's copy on the server is one for all tabs: words it could not put back were deleted."""
    got = _tab("""
server = { "entry-content": "the other tab's", "chat-input": "asked there" }; page["entry-content"].value = "typed here";
await typedWords("restore");
out.locked = readable(); out.sealed = sealedNow();
page["entry-content"].value = ""; await typedWords("restore");
""")
    assert got["sealed"] == [["vault", {"entry-content": "the other tab's"}]] and "the other tab's" not in got["locked"]
    assert got["server"] is None, "the next Lock pressed in any tab writes over what the server holds"
    assert got["page"]["entry-content"] == "the other tab's" and got["page"]["chat-input"] == "asked there"
    assert "sealedKept" not in got["kept"]


def test_where_nothing_can_be_sealed_the_other_tabs_words_stay_on_the_server():
    got = _tab("""
server = { "entry-content": "the other tab's" }; page["entry-content"].value = "typed here";
await typedWords("restore");
""", key=False)
    assert got["page"]["entry-content"] == "typed here" and got["server"] == {"entry-content": "the other tab's"}


# --- a seal goes only when its words are back -----------------------------------------


def test_words_whose_box_holds_others_stay_sealed_are_said_and_can_be_picked_up():
    """Both tabs had words in Capture. The one unlocked second showed the first one's, and its own were gone everywhere."""
    got = _tab("""
page["entry-content"].value = "kestrel in this tab"; page["chat-input"].value = "asked here";
await typedWords("leave");
page["entry-content"].value = "merlin from the other";
await typedWords("restore");
out.shown = page["entry-content"].value; out.sealed = sealedNow(); out.said = [...toasts];
await press("kestrel in this tab"); out.after = sealedNow();
""")
    assert got["shown"] == "merlin from the other" and got["page"]["chat-input"] == "asked here"
    assert got["sealed"] == [["vault", {"entry-content": "kestrel in this tab"}]], "only what still waits"
    assert any("still wait" in text for text in got["said"])
    assert got["page"]["entry-content"] == "merlin from the other\n\nkestrel in this tab"
    assert got["after"] == [] and got["tab"] == []


def test_a_second_lock_does_not_write_over_words_waiting_for_their_private_space():
    """Typed in a private space, whose password was put off; then another lock, in an ordinary space."""
    got = _tab("""
scope = "space"; page["chat-input"].value = "kestrel in private";
await typedWords("leave");
scope = "vault"; shutNow.space = true; await typedWords("restore");
page["entry-content"].value = "merlin"; await typedWords("leave");
out.sealed = sealedNow(); await typedWords("restore"); out.first = [page["entry-content"].value, page["chat-input"].value];
delete shutNow.space; await typedWords("restore"); out.open = page["chat-input"].value;
scope = "space"; await typedWords("restore");
""")
    #: Open is not enough (the security read of 2026-12-27): they come back in a private space alone.
    assert got["open"] == ""
    assert got["sealed"] == [["space", {"chat-input": "kestrel in private", "@in": "shed"}], ["vault", {"entry-content": "merlin"}]]
    assert got["first"] == ["merlin", ""] and got["page"]["chat-input"] == "kestrel in private" and got["tab"] == []


def test_what_waits_is_sealed_again_under_its_own_lock():
    got = _tab("""
scope = "space"; page["entry-content"].value = "kestrel in private"; page["chat-input"].value = "back at once";
await typedWords("leave");
scope = "vault"; page["entry-content"].value = "merlin"; await typedWords("restore"); out.sealed = sealedNow();
""")
    #: All of it: "back at once" came back to an ordinary space's chat box until the security read of 2026-12-27.
    assert got["sealed"] == [["space", {"entry-content": "kestrel in private", "chat-input": "back at once", "@in": "shed"}]]
    assert got["page"]["chat-input"] == ""


def test_a_private_reminders_edit_waits_sealed_for_its_form_and_is_never_stored():
    """It goes to the form in memory (reminder-edit.js); before that file is in, it stays sealed and nothing asks about it."""
    got = _tab("""
typedWords("away", { "@shut-edits": '{"4":{"now":["kestrel"]}}', "@in": "shed" });
scope = "space"; inside = "barn"; await typedWords("restore"); out.barn = sealedNow().length;
inside = "shed"; await typedWords("restore"); out.early = sealedNow().length; out.said = toasts.length;
api.shutEdits = {}; await typedWords("restore"); out.edits = api.shutEdits;
""")
    assert [got["barn"], got["early"], got["said"]] == [1, 1, 0]
    assert got["edits"] == {"4": {"now": ["kestrel"]}} and got["kept"] == {}


def test_a_desk_that_could_not_be_sealed_keeps_the_servers_copy():
    """Leaving a private space with no key: the desk's draft is in this window's memory alone, so the server's stays."""
    source = (JS / "vault-unlock.js").read_text(encoding="utf-8")
    assert "if (sealed && words[\"@desk\"]" in source
    got = _tab("""
keyed = false; window.heldFilesKeep.seal = async () => null; scope = "space";
await typedWords("away", { "chat-input": "kestrel" }); out.none = sealedNow().length;
keyed = true; await typedWords("restore"); out.back = page["chat-input"].value;
""")
    assert got["none"] == 0 and got["back"] == "kestrel"


def test_a_private_edit_the_server_would_not_take_stays_sealed():
    got = _tab("""
document.dispatchEvent = () => api.heldAway && (api.heldAway["note:5"] = JSON.stringify({ at: 9, content: "kestrel edit" }));
await typedWords("leave");
document.dispatchEvent = () => {};
refuse = true; await typedWords("restore"); out.sealed = sealedNow().length; out.said = toasts.length;
refuse = false; serverHeld = { "note:5": JSON.stringify({ at: 4, content: "older" }) }; await typedWords("restore");
""")
    assert got["sealed"] == 1 and got["said"] == 1
    assert json.loads(got["puts"][0]["held"]["note:5"])["content"] == "kestrel edit" and "sealedKept" not in got["kept"]


def test_a_newer_private_edit_on_the_server_is_not_written_over():
    got = _tab("""
document.dispatchEvent = () => api.heldAway && (api.heldAway["note:5"] = JSON.stringify({ at: 4, content: "kestrel edit" }));
await typedWords("leave");
document.dispatchEvent = () => {};
serverHeld = { "note:5": JSON.stringify({ at: 9, content: "newer" }) }; await typedWords("restore"); out.sealed = sealedNow().length;
await press("kestrel edit"); out.after = sealedNow().length;
""")
    assert got["puts"] == [] and got["sealed"] == 1 and got["after"] == 0
    assert got["page"]["entry-content"] == "kestrel edit" and got["kept"]["captureDraftPrivate"] == "true"


def test_a_kept_copy_waits_while_its_store_holds_other_words_and_not_for_the_same_ones():
    steps = """
prefs.set("quickNoteDraft", "kestrel quick");
await typedWords("leave");
prefs.set("quickNoteDraft", "%s"); await typedWords("restore"); out.sealed = sealedNow().map((one) => one[1]);
"""
    assert _tab(steps % "merlin")["sealed"] == [{"@quickNoteDraft": "kestrel quick"}]
    assert _tab(steps % "kestrel quick")["sealed"] == []


def test_words_that_waited_in_memory_are_sealed_by_the_next_lock_not_replaced():
    """No key at the first lock; one by the second. The page goes after it, so what waited must be sealed too."""
    steps = """
keyed = false; page["entry-content"].value = "kestrel"; out.first = await typedWords("leave");
page["entry-content"].value = "merlin"; await typedWords("restore");
keyed = true; out.second = await typedWords("%s"); out.sealed = sealedNow().map((one) => one[1]);
"""
    left = _tab(steps % "leave")
    assert left["first"] is False and left["second"] is True
    assert sorted(one["entry-content"] for one in left["sealed"]) == ["kestrel", "merlin"]
    kept = _tab(steps % "keep")
    assert kept["second"] is True and kept["sealed"] == [{"entry-content": "kestrel"}] and kept["server"] == {"entry-content": "merlin"}


def test_a_full_store_leaves_the_old_seal_and_loses_nothing():
    got = _tab("""
page["entry-content"].value = "kestrel"; page["chat-input"].value = "asked";
await typedWords("leave");
page["entry-content"].value = "merlin"; tabStorage.setItem = () => { throw new Error("full"); };
await typedWords("restore"); out.sealed = sealedNow().map((one) => one[1]);
""")
    assert got["sealed"] == [{"entry-content": "kestrel", "chat-input": "asked"}] and got["page"]["chat-input"] == "asked"


def test_private_words_come_back_private():
    got = _tab("""
globalThis.noteBoxPrivate = () => true; page["entry-content"].value = "kestrel";
await typedWords("leave"); prefs.set("captureDraftPrivate", false); await typedWords("restore");
""")
    assert got["page"]["entry-content"] == "kestrel" and got["kept"]["captureDraftPrivate"] == "true"


# --- the wiring: each of these taken out left every test green ------------------------


def test_the_seal_outlives_the_purge_of_the_tab():
    got = _tab("""
page["entry-content"].value = "kestrel"; tab["note-filter"] = "merlin";
await typedWords("leave"); await typedWords("drop");
""")
    assert got["tab"] == ["sealed-typed"]


def test_a_page_that_opened_is_one_a_lock_can_close():
    start = _cut(app_js_text(), "function startApp() {", "waits: false });\n")
    got = _node(f"""
const lockNow = {{}}, document = {{ getElementById: () => null }};
{start} }}
startApp(); console.log(JSON.stringify(lockNow));
""")
    assert got == {"open": True, "waits": False}


def test_a_private_edit_goes_into_the_seal_once_the_session_is_gone():
    hold = _cut((JS / "note-edit-kept.js").read_text(encoding="utf-8"), "  async function holdDraft(key, text", "  //: The held draft: ")
    got = _node(f"""
const document = {{ addEventListener() {{}} }}, window = document, prefs = {{ has: () => false }}, spacesCache = [], allEntries = [], activeSpaceId = () => "all";
const sent = [], SPACE_ALL = "all", api = async (path) => {{ sent.push(path); return {{ ok: true, json: () => ({{}}) }}; }};
{hold}
(async () => {{
  api.heldAway = {{}}; const said = await holdDraft("note:5", "kestrel"); const caught = api.heldAway;
  api.heldAway = null; await holdDraft("note:5", "merlin");
  console.log(JSON.stringify({{ said, caught, sent }}));
}})();
""")
    assert got == {"said": {"held": True}, "caught": {"note:5": "kestrel"}, "sent": ["/kept-words"]}


def test_what_seals_the_words_is_there_before_a_lock():
    """After one it cannot be fetched: the session is gone."""
    lines = (JS / "lazy-entries.js").read_text(encoding="utf-8").splitlines()
    warm = "\n".join(line for line in lines if line.startswith("whenScriptsLoaded().then(() => setTimeout("))
    got = _node(f"""
const asked = [], whenScriptsLoaded = () => ({{ then: (work) => work() }}), setTimeout = (work, ms) => work(ms);
const ensureModule = (name) => asked.push(name);
{warm}
console.log(JSON.stringify(asked));
""")
    assert {"vault", "heldFiles"} <= set(got)


@pytest.mark.parametrize("where", ["sealed-typed", "sealedKept", ""])
def test_a_page_that_opened_with_no_password_asks_for_the_sealed_words(where):
    """Another tab was unlocked first. When the private spaces open the server is asked whatever is here: words a Lock
    pressed in one sealed there were never asked for again (the read of 2026-12-27)."""
    source = (JS / "kept-words.js").read_text(encoding="utf-8")
    asks = source[source.index("  const typedBack = ") : source.rindex("})();")]
    got = _node(f"""
const heard = {{}}, asked = [], where = {json.dumps(where)}, locked = () => false;
const document = {{ addEventListener: (name, work) => (heard[name] = work) }}, prefs = {{ has: (key) => key === where }};
globalThis.window = {{ typedWords: (action) => asked.push(action) }};
Object.defineProperty(globalThis, "sessionStorage", {{ configurable: true, value: {{ getItem: (key) => (key === where ? "[]" : null) }} }});
{asks}
heard["private-spaces-open"]();
console.log(JSON.stringify(asked));
""")
    assert got == (["restore", "restore"] if where else ["restore"])


@pytest.mark.parametrize("left", ["leave", "keep", "spaceleave"])
def test_words_typed_in_one_private_space_are_not_put_in_anothers_box(left):
    """Both are under one lock, and the box of the second was filled with the first's words."""
    go = f'await typedWords("{left}");' if left != "spaceleave" else 'heard.spaceleave(); await new Promise((done) => setTimeout(done, 20));'
    got = _tab(f"""
page.question = box("question"); scope = "space"; page.question.value = "kestrel in the shed";
{go}
if (server) server["@space"] = "1";
inside = "barn"; await typedWords("restore"); out.barn = page.question.value; out.said = toasts.length;
menu.length = 0; await typedWords("open"); out.listed = menu.some((row) => row.label.includes("kestrel"));
inside = "shed"; await typedWords("restore");
""")
    assert (got["barn"], got["said"], got["listed"]) == ("", 0, False)
    assert got["page"]["question"] == "kestrel in the shed"


def test_words_of_a_private_space_that_is_gone_come_back_in_another():
    got = _tab("""
page.question = box("question"); scope = "space"; page.question.value = "kestrel in the shed"; await typedWords("leave");
spacesCache.shift(); inside = "barn"; await typedWords("restore");
""")
    assert got["page"]["question"] == "kestrel in the shed"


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
    for name in ("libraryBaseItems", "librarySignature", "graphNodesRef", "gcTab", "graphSearch", "fullNodes", "fullEdges", "gcLabelWidth"):
        assert name in table
