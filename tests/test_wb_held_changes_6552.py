"""Board changes held while the app is away (L-general-6552, the findings of the 2026-12-27 review; kept on the device
through a closed window and a crash, L-whiteboard-10100).

The page's own outbox (whiteboard-instances.js) in node, with a stand-in for the seal and the server: what is sent
where, what rests readable in this browser's store, who sends what a closed window left, and what the person is told. The real seal and the real server are
driven by tests/test_wb_offline_outbox.py and tests/test_board_kept_live.py.
"""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR
from tests._js_run import function as js_function

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")

PAGE = r"""
const vm = require("vm"), fs = require("fs");
const code = fs.readFileSync(process.argv[1], "utf8");
const store = new Map();   // this browser's IndexedDB, read by every window: a new page() is a window opened
const tab = new Map();     // sessionStorage, where a page of before kept them
const open = new Map();    // the windows that are open, by name, to what waits for each to go
const server = { calls: [], fail: () => null, ids: 100, rows: new Map() };
const rest = () => new Promise((done) => setTimeout(done, 20));
const say = (v) => console.log(JSON.stringify(v));
function page(state = {}) {
  const heard = {}, hear = (t, f) => (heard[t] ||= []).push(f);
  const p = { space: "home", key: "open", full: false, toasts: [], copied: [], over: [], notebook: "mine", ring: "k1", by: `w-${open.size}-${Math.random()}`, ...state };
  open.set(p.by, []);
  //: Closed or crashed: nothing of its memory is left, and its name is free.
  p.close = () => { const waits = open.get(p.by); open.delete(p.by); p.away = true; for (const then of waits || []) then(); };
  p.fire = (t, e = {}) => { for (const f of heard[t] || []) f({ type: t, ...e }); };
  const lock = () => (p.space === "shed" ? "space" : "vault");
  const box = (text) => Buffer.from(text).toString("base64");
  const seal = (scope) => async (text) => ({ scope: scope || lock(), ring: p.ring, box: box(text) });
  const has = (scope) => p.key === "off" || (p.key === "open" && !(p.shut && scope === "space"));
  const keep = {
    seal: async (text, scope) => (p.key === "off" ? { scope: "", text } : has(scope) ? seal(scope)(text) : null),
    sealer: (scope) => (p.key === "open" && has(scope) ? seal(scope) : null),
    unseal: async (s) => (!s.scope ? s.text : p.key === "open" && s.ring === p.ring && has(s.scope) ? Buffer.from(s.box, "base64").toString() : null),
    scope: async () => lock(), locked: () => p.key === "locked", letGo() {}, waiting: () => (p.offered = true), restore() {},
    pack: async ({ files }, scope) => (has(scope) ? { files: files.map((f) => ({ held: { scope: scope, about: box(f.name), data: box(f.bytes) } })) } : null),
    unpack: async ({ files }) => ({ files: files.map(({ held }) => (
      { name: Buffer.from(held.about, "base64").toString(), bytes: Buffer.from(held.data, "base64").toString() })) }),
    rows: {
      by: p.by, locks: true, notebook: () => p.notebook, needed: () => p.key !== "off", has,
      read: async (slot) => structuredClone([...store.values()].filter((row) => row.slot === slot)),
      write: async (put, gone = []) => {
        if (put.length && (p.full === true || (p.full && put.length > p.full))) throw new Error("QuotaExceededError");
        for (const id of gone) store.delete(id);
        for (const row of put) store.set(row.id, structuredClone(row));
      },
      freed: (name, then) => new Promise((done) => {
        const go = () => done(then());
        if (open.has(name)) open.get(name).push(go); else go();
      }),
    },
  };
  const kind = (base) => ({ list: base + "s", base: "/whiteboard/" + base + "s", payload: (d) => ({ data: d.data, kind: d.kind, board_id: d.board_id, x: d.x, y: d.y }) });
  const blob = () => [...store.values()].map((row) => JSON.stringify(row)).join(" ");
  const ctx = {
    console, Buffer, TypeError, URL: { createObjectURL: (f) => `blob:${p.by}/${f.name}`, revokeObjectURL() {} }, structuredClone, JSON,
    setTimeout: (f, ms) => (ms > 1000 ? 0 : setTimeout(f, ms || 0)), clearTimeout,
    window: { addEventListener: hear, currentBoardId: null, heldFilesKeep: keep },
    document: { addEventListener: hear, dispatchEvent: (e) => p.fire(e.type, e), querySelectorAll: () => [],
      getElementById: (id) => (id === "lock-overlay" ? { classList: { contains: () => p.key !== "locked" } } : null) },
    sessionStorage: { getItem: (k) => tab.get(k) ?? null, removeItem: (k) => tab.delete(k), setItem: (k, v) => tab.set(k, String(v)) },
    FormData: class { constructor() { this.parts = {}; } append(k, v) { this.parts[k] = v; } }, authHeaders: () => ({}),
    ensureModule: async () => true, heldFilesKeep: keep, navigator: {}, activeSpaceId: () => p.space,
    spacesCache: [{ id: "home" }, { id: "work" }, { id: "shed", is_private: true }],
    api: { later: (e) => !e.status || Boolean(e.isLockout) || e.status >= 500 || e.status === 429 },
    apiJson: async (path, init = {}) => {
      const space = init.headers?.["X-Workspace-ID"] ?? p.space;
      const body = init.body?.parts ? { file: init.body.parts.file.bytes } : init.body ? JSON.parse(init.body) : null;
      const call = { method: init.method || "GET", path, space, body, held: init.headers?.["X-Held-For"] };
      const error = p.away ? new TypeError("Failed to fetch") : server.fail(call);
      if (error) throw error;
      if (path === "/health") return {};
      server.calls.push(call);
      if (path.startsWith("/whiteboard/made/")) {
        if (server.rows.delete(path.split("/").pop())) return { status: "ok" };
        throw refusal(404, "That item could not be found.");
      }
      const known = body?.client_key && server.rows.get(body.client_key);
      if (known) return structuredClone(known); // as wb_items.py `_made_by_key`
      if (path === "/media/upload") return { url: `/media/${server.calls.length}` };
      if (call.method === "POST" && body.client_key) server.rows.set(body.client_key, { ...body, id: ++server.ids });
      if (server.lose?.(call)) throw new TypeError("the answer was lost");
      if (body?.client_key) return structuredClone(server.rows.get(body.client_key));
      return call.method === "POST" ? { ...body, id: ++server.ids } : { ...body };
    },
    WB_KIND_INFO: { object: kind("object"), sketch: kind("sketch"), node: kind("node") },
    wbPushUndo(step) { (globalThis.steps ||= []).push(step); },
    wbZoom: {}, wbState: null, wbRemapUndoIds() {}, wbScheduleRender() {}, wbIsLinkSketch: () => false,
    refreshEntries: async () => {}, toast: (text, error, more) => p.toasts.push({ text, more }), dismissToast() {},
    voiceLine: (a, b, c) => `${b}: ${c}`, recordBrowserLog() {}, copyToClipboard: (text) => p.copied.push(text),
  };
  ctx.toast.over = (about) => { p.over.push(about); p.toasts = p.toasts.filter((t) => t.more?.about !== about); };
  ctx.window.window = ctx.window;
  vm.createContext(ctx); vm.runInContext(code, ctx);
  Object.assign(p, { ctx, outbox: ctx.window.wbInstances.outbox });
  //: As the board does it: a text box made while the app is away, then more typed into it.
  p.make = (words, board = null) => p.outbox.create("object", { kind: "text", data: { content: words }, board_id: board, x: 1, y: 1 });
  p.move = (id, words, x) => {
    const item = { id, kind: "text", data: { content: words }, board_id: null, x, y: 1 };
    p.outbox.hold(new TypeError("away"), "object", item);
    return item;
  };
  p.atRest = blob;
  p.kept = () => [...store.values()].filter((row) => row.slot === "board").sort((a, b) => a.when - b.when || a.order - b.order);
  p.said = () => p.toasts.map((t) => t.text).join(" | ");
  p.press = (label) => { for (const t of p.toasts.filter((t) => t.more?.action?.[0].startsWith(label))) t.more.action[1](); };
  return p;
}
const refusal = (status, detail, code) => Object.assign(new Error(typeof detail === "string" ? detail : "refused"), { status, detail, body: { detail, code } });
"""


def _page(script: str):
    out = subprocess.run(
        ["node", "-e", PAGE + "(async () => {" + script + "; process.exit(0)})();", str(JS_DIR / "whiteboard-instances.js")],
        capture_output=True, text=True, timeout=60, check=False,
    )
    assert out.returncode == 0, out.stderr[-2000:]
    return json.loads(out.stdout.strip().splitlines()[-1])


def test_a_held_change_is_sent_to_the_space_it_was_made_in() -> None:
    """High 1: it went to whichever space was open when the app came back (refused and dropped, or into the wrong one)."""
    got = _page("""
const one = page({ away: true }); await rest();
await one.make("made at home"); one.move(7, "moved at home", 50); await rest();
one.space = "work"; one.away = false; await one.outbox.flush(); await rest();
say(server.calls.map((c) => [c.method, c.space]))""")
    assert got == [["POST", "home"], ["PUT", "home"]]


def test_private_words_held_through_an_outage_never_go_to_an_ordinary_space() -> None:
    """The leak itself: made in a private space with the app away, another space open when it came back. The code before
    15ce430f sends both to "home", whose rows are stored readable."""
    got = _page("""
const one = page({ away: true, space: "shed" }); one.ctx.plural = (n, noun) => `${n} ${noun}`; await rest();
await one.make("osprey nest"); one.move(7, "osprey eggs", 50); await rest();
one.space = "home"; one.fire("spacechange"); one.away = false; await one.outbox.flush(); await rest(); await rest();
say(server.calls.map((c) => [c.method, c.space, c.body.data.content]))""")
    assert got == [["POST", "shed", "osprey nest"], ["PUT", "shed", "osprey eggs"]]


def test_a_held_change_keeps_its_space_through_a_reload() -> None:
    got = _page("""
const one = page({ away: true }); await rest();
await one.make("made at home"); await rest();
one.close(); const two = page({ space: "work" }); await rest(); await rest();
say(server.calls.map((c) => [c.method, c.space]))""")
    assert got == [["POST", "home"]]


def test_a_boards_words_never_rest_readable_in_the_tab() -> None:
    """High 2: written plain on the way to a lock, and on the way out of a page seen under all spaces."""
    got = _page("""
const one = page({ away: true, space: "all" }); await rest();
const made = await one.make("osprey nest"); await rest();
const seen = [one.atRest().includes("osprey")];
one.fire("typed-words-keep"); await rest(); seen.push(one.atRest().includes("osprey"));
one.fire("pagehide"); await rest(); seen.push(one.atRest().includes("osprey"));
made.data.content = "osprey eggs"; one.outbox.waiting(made); await rest(); seen.push(one.atRest().includes("osprey"));
const rests = one.atRest().length > 0;
one.close(); const two = page({ space: "all" }); await rest(); await rest();
say([seen, rests, server.calls.map((c) => c.body.data.content)])""")
    assert got == [[False, False, False, False], True, ["osprey eggs"]]


def test_a_private_spaces_words_are_sealed_under_its_own_lock() -> None:
    got = _page("""
const one = page({ away: true, space: "shed" }); await rest();
await one.make("osprey nest"); await rest();
say([one.kept().map((row) => row.sealed.scope), one.atRest().includes("osprey")])""")
    assert got == [["space"], False]


def test_with_no_key_nothing_is_written_and_the_window_is_said_to_hold_it() -> None:
    got = _page("""
const one = page({ away: true, key: "gone" }); await rest();
await one.make("osprey nest"); await rest();
say([one.atRest().includes("osprey"), await one.outbox.settled(), one.toasts.at(-1).text])""")
    assert got[:2] == [False, False]
    assert "in this window only" in got[2] and "close or reload" in got[2], got


def test_held_changes_outlive_a_lock_and_a_reload() -> None:
    """High 3: marked as sealed before the seal had worked, so Lock while the app was away, then a reload, lost them."""
    got = _page("""
const one = page({ away: true }); await rest();
await one.make("osprey nest"); await rest();
one.fire("typed-words-keep"); one.key = "locked"; one.fire("lockscreen"); await rest();
one.fire("pagehide"); await rest();
one.close(); const two = page({ key: "locked" }); await rest(); await rest();
const before = server.calls.length;
two.key = "open"; two.fire("lockscreen"); await rest(); await rest();
say([before, server.calls.map((c) => c.body.data.content)])""")
    assert got == [0, ["osprey nest"]]


def test_a_full_store_is_said_and_not_called_kept() -> None:
    """Medium: the failure was swallowed while the toast said the change was kept."""
    got = _page("""
const one = page({ away: true, full: true }); await rest();
await one.make("osprey nest"); await rest();
say([await one.outbox.settled(), one.toasts.at(-1).text, one.outbox.size])""")
    assert got[0] is False and "in this window only" in got[1] and got[2] == 1, got


@pytest.mark.parametrize(("fails", "tries", "left"), [(2, 3, 0), (99, 4, 1)])
def test_the_app_back_in_the_middle_of_the_second_try_is_heard_too(fails, tries, left) -> None:
    """2026-12-27: one more try followed the one it came back in, and none followed that: a drag waited out the timer.
    Where each failure brings another sign (its probe answers, its save does not) the tries still end."""
    got = _page("""
const one = page({ away: true }); await rest();
one.move(7, "dragged", 10);
let tries = 0;
server.fail = (c) => {
  if (!c.path.endsWith("/7") || ++tries > FAILS) return null;
  one.fire("online");
  return new TypeError("Failed to fetch");
};
one.away = false; await one.outbox.flush(); await rest();
say([tries, one.outbox.size])""".replace("FAILS", str(fails)))
    assert got == [tries, left]


def test_a_locked_private_space_or_a_failing_item_does_not_hold_up_the_rest() -> None:
    """Low: a repeating 500 blocked the queue, and a 423 answer was not kept at all."""
    got = _page("""
const one = page({ away: true }); await rest();
one.move(7, "shut away", 10); one.move(8, "broken", 20); one.move(9, "fine", 30);
const late = { id: 6, kind: "text", data: { content: "answered 423" }, board_id: null, x: 1, y: 1 };
const held = one.outbox.hold(refusal(423, "locked"), "object", late);
server.fail = (c) => (c.path.endsWith("/7") ? refusal(423, "locked") : c.path.endsWith("/8") ? refusal(500, "boom") : null);
one.away = false; await one.outbox.flush(); await rest();
say([held, server.calls.map((c) => c.path.split("/").pop()), one.outbox.size])""")
    assert got == [True, ["9", "6"], 2]


def test_a_move_of_something_changed_since_keeps_both_wordings() -> None:
    """Medium: PUT over the newer copy. The resend says how long it waited; refused as changed, the held words go
    beside as a new box and the newer ones stay."""
    got = _page("""
const one = page({ away: true }); await rest();
one.move(7, "typed while away", 10);
server.fail = (c) => (c.method === "PUT" ? refusal(409, { current: { data: { content: "newer" }, x: 1, y: 1 } }, "changed_since") : null);
one.away = false; await one.outbox.flush(); await rest(); await one.outbox.flush(); await rest();
say([server.calls.map((c) => [c.method, c.body.data.content, c.body.x]), one.outbox.size, one.toasts.map((t) => t.text).join(" | ")])""")
    assert got[0] == [["POST", "typed while away", 34]] and got[1] == 0, got
    assert "changed since" in got[2], got


def test_a_resend_says_how_long_it_waited() -> None:
    got = _page("""
const one = page({ away: true }); await rest();
one.move(7, "words", 10); await rest();
one.away = false; await one.outbox.flush();
say(server.calls.map((c) => Number(c.held) >= 0 && c.held !== undefined))""")
    assert got == [True]


def test_a_move_the_server_already_has_is_let_go_quietly() -> None:
    got = _page("""
const one = page({ away: true }); await rest();
one.move(7, "same", 10);
server.fail = (c) => (c.method === "PUT" ? refusal(409, { current: { data: { content: "same" }, x: 10, y: 1 } }, "changed_since") : null);
one.away = false; const before = one.toasts.length; await one.outbox.flush(); await rest();
say([server.calls.length, one.outbox.size, one.toasts.slice(before).map((t) => t.text)])""")
    assert got[:2] == [0, 0] and not any("changed since" in t for t in got[2]), got


def test_a_refused_text_box_offers_its_words() -> None:
    got = _page("""
const one = page({ away: true }); await rest();
await one.make("osprey nest");
server.fail = () => refusal(422, "too much");
one.away = false; await one.outbox.flush(); await rest();
say(one.toasts.filter((t) => t.more?.action).map((t) => [t.text, t.more.action[0]]))""")
    assert got and got[0][1] == "Copy its words", got


def test_a_space_the_list_cannot_name_is_sealed_under_the_private_lock():
    """A list that could not be read: the private key, never whichever was fetched last, and no key is no copy. What
    is made in All is the default space's (which cannot be private), so it rests under the vault's: it waited for a
    private unlock after a restart (the security read of 2026-12-27)."""
    got = _page("""
const one = page({ away: true, space: "all" }); await rest();
await one.make("seen under all"); await rest();
one.ctx.spacesCache = []; one.space = "home"; await one.make("no list"); await rest();
say(one.kept().map((r) => r.sealed.scope))""")
    assert got == ["vault", "space"]


def test_a_change_never_goes_out_under_all():
    """Its own space: the item's, else the board's, else the default one. Sent under All with the private spaces
    shut, a private item read as deleted and its words were made again in the default space."""
    got = _page("""
const one = page({ away: true, space: "all" }); await rest();
one.ctx.wbState = { space: "shed", objects: [], nodes: [], sketches: [] };
one.ctx.window.currentBoardId = 4;
const item = { id: 7, kind: "text", data: { content: "private" }, board_id: null, workspace_id: "shed", x: 1, y: 1 };
one.outbox.hold(new TypeError("away"), "object", item, "all");
await one.make("on the shed board", 4); await one.make("on the scratch board"); await rest();
one.away = false; await one.outbox.flush(); await rest();
say(server.calls.map((c) => [c.method, c.space, c.held !== undefined]))""")
    assert got == [["PUT", "shed", True], ["POST", "shed", True], ["POST", "default", True]]


def test_a_refused_change_stays_until_the_owner_discards_it():
    """A 404 took it out of the list with only a toast: nothing held is dropped until it is sent or discarded."""
    got = _page("""
const one = page({ away: true }); await rest();
await one.make("osprey nest", 4); one.move(7, "", 10);
server.fail = () => refusal(404, "That board could not be found.");
one.away = false; await one.outbox.flush(); await rest(); await one.outbox.flush(); await rest();
const kept = [one.outbox.size, one.kept().length];
one.close(); const two = page({ away: true }); await rest(); await rest();
const after = two.outbox.size;
two.press("Copy their words"); two.press("Discard them");
await rest();
say([kept, after, two.outbox.size, two.kept().length])""")
    assert got == [[2, 2], 2, 0, 0]


def test_a_change_that_waits_for_the_private_unlock_is_said():
    got = _page("""
const one = page({ away: true, space: "shed" }); await rest();
await one.make("behind the private lock"); await rest();
one.close(); const two = page({ away: true, shut: true }); await rest(); await rest();
two.fire("server-back"); await rest();
say(two.toasts.map((t) => t.text))""")
    assert got == ["1 board change kept on this device waits for your private spaces to be unlocked."]


# --- a closed window, a crash and a restart of the computer (L-whiteboard-10100) --------------------------------


def test_what_a_closed_window_left_is_sent_by_the_next_once_and_in_order() -> None:
    got = _page("""
const one = page({ away: true }); await rest();
await one.make("first", 4); one.move(7, "second", 10); await one.make("third"); await rest();
const [size, kept] = [one.outbox.size, one.kept().length];
one.close();
const two = page({ space: "work" }); await rest(); await rest();
two.close(); page(); await rest(); await rest();
say([size, kept, server.calls.map((c) => [c.method, c.body.data.content, c.body.board_id, c.space]), store.size])""")
    assert got == [3, 3, [["POST", "first", 4, "home"], ["PUT", "second", None, "home"], ["POST", "third", None, "home"]], 0]


def test_another_open_window_takes_nothing_while_its_owner_lives_and_all_of_it_after() -> None:
    got = _page("""
const one = page({ away: true }); await rest();
await one.make("osprey"); await rest();
const two = page(), three = page(); await rest(); await rest();
const during = server.calls.length;
one.close(); await rest(); await rest();
say([during, server.calls.map((c) => c.body.data.content), two.outbox.size, three.outbox.size, store.size])""")
    assert got == [0, ["osprey"], 0, 0, 0]


def test_a_crash_right_after_a_change_landed_makes_no_second_one() -> None:
    """The row was still on the disk when the machine went: the next window sends it again, under the same key."""
    got = _page("""
const one = page({ away: true }); await rest();
await one.make("osprey"); await rest();
const row = structuredClone(one.kept()[0]);
one.away = false; await one.outbox.flush(); await rest();
one.close(); store.set(row.id, row);
page(); await rest(); await rest();
say([server.calls.map((c) => c.method), server.rows.size, store.size])""")
    assert got == [["POST", "POST"], 1, 0]


def test_a_change_made_after_a_create_whose_answer_was_lost_is_saved() -> None:
    """The resend answered with the row as the first send made it, and what was typed since was called saved."""
    got = _page("""
server.lose = (c) => c.method === "POST" && !server.lost && (server.lost = true);
const one = page(); await rest();
const item = await one.make("typed first"); await rest();
item.data.content = "typed second"; one.outbox.waiting(item); await rest();
await one.outbox.flush(); await rest();
say([server.rows.size, server.calls.map((c) => [c.method, c.body.data.content]), one.outbox.size])""")
    assert got == [1, [["POST", "typed first"], ["POST", "typed second"], ["PUT", "typed second"]], 0]


def test_a_move_whose_answer_was_lost_is_not_taken_for_someone_elses() -> None:
    got = _page("""
const one = page({ away: true }); await rest();
const item = one.move(7, "words", 10); await rest();
one.away = false; let had = null, first = true;
server.fail = (c) => { if (c.method !== "PUT") return null; if (first) { first = false; had = c.body; return new TypeError("lost"); }
  return had && Number(c.held) > 0 ? refusal(409, { current: had }, "changed_since") : null; };
await new Promise((d) => setTimeout(d, 5)); await one.outbox.flush();
item.x = 90; one.outbox.hold(new TypeError("away"), "object", item); await rest();
await new Promise((d) => setTimeout(d, 5)); had = { ...had };
const seen = []; const fail = server.fail; server.fail = (c) => { const e = fail(c); if (e) had = null; return e; };
await one.outbox.flush(); await rest();
say([server.calls.filter((c) => c.method !== "GET").map((c) => [c.method, c.body.x]), one.outbox.size, one.said().includes("changed since")])""")
    assert got == [[["PUT", 90]], 0, False]


def test_another_notebooks_changes_are_never_sent() -> None:
    """Two notebooks can take turns at one address. With sign-in off only the notebook's own number tells; with it on,
    the key does."""
    got = _page("""
const one = page({ away: true, key: "off", notebook: "theirs" }); await rest();
await one.make("theirs"); await rest(); one.close();
const two = page({ key: "off" }); await rest(); await rest();
const plain = [server.calls.length, store.size, two.said()];
two.press("Discard it"); await rest(); plain.push(store.size); two.close();
const three = page({ away: true, ring: "k0" }); await rest(); await three.make("sealed"); await rest(); three.close();
const four = page(); await rest(); await rest();
say([plain, server.calls.length, four.said()])""")
    said = "1 board change kept on this device is from another notebook, or from before the password was reset, and can't be sent here."
    assert got == [[0, 1, said, 0], 0, said]


def test_changes_kept_plain_are_sealed_once_sign_in_is_on() -> None:
    got = _page("""
const one = page({ away: true, key: "off" }); await rest();
await one.make("osprey nest"); await rest();
const plain = one.atRest().includes("osprey"); one.close();
const two = page({ away: true }); await rest(); await rest();
say([plain, two.atRest().includes("osprey"), two.kept().map((r) => r.sealed.scope)])""")
    assert got == [True, False, ["vault"]]


def test_a_picture_kept_with_its_change_goes_up_from_the_next_window() -> None:
    got = _page("""
const one = page({ away: true }); await rest();
const url = one.outbox.keepFile({ name: "osprey.png", bytes: "PIXELS" });
await one.outbox.create("object", { kind: "image", data: { url }, board_id: 4, x: 1, y: 1 }); await rest();
const kept = [store.size, one.outbox.unsafe, one.atRest().includes("PIXELS"), one.atRest().includes("osprey")]; one.close();
const two = page(); await rest(); await rest();
say([kept, server.calls.map((c) => [c.path, c.body.file ?? c.body.data.url]), store.size])""")
    assert got == [[2, False, False, False], [["/media/upload", "PIXELS"], ["/whiteboard/objects", "/media/1"]], 0]


def test_a_picture_that_is_not_there_is_said_and_its_change_not_sent() -> None:
    got = _page("""
const one = page({ away: true }); await rest();
const url = one.outbox.keepFile({ name: "osprey.png", bytes: "PIXELS" });
await one.outbox.create("object", { kind: "image", data: { url }, board_id: 4, x: 1, y: 1 }); await rest(); one.close();
for (const id of [...store.keys()]) if (id.startsWith("board-file")) store.delete(id);
const two = page(); await rest(); await rest();
say([server.calls.length, two.outbox.size, two.said().includes("its picture could not be kept")])""")
    assert got == [0, 1, True]


def test_a_picture_nothing_names_is_offered_for_the_library() -> None:
    got = _page("""
const one = page({ away: true }); await rest();
one.outbox.keepFile({ name: "osprey.png", bytes: "PIXELS" }); await rest(); one.close();
const two = page(); await rest(); await rest();
say([[...store.values()].map((r) => r.slot), Boolean(two.offered)])""")
    assert got == [["uploads"], True]


def test_a_link_kept_with_the_boxes_it_joins_names_the_new_rows() -> None:
    """In a later window, with no board open: the pending ids are only in the sealed rows."""
    got = _page("""
const one = page({ away: true }); await rest();
const [a, b] = [await one.make("a", 4), await one.make("b", 4)];
await one.outbox.create("sketch", { data: JSON.stringify({ type: "link", from: a.id, to: b.id }), board_id: 4, x: 0, y: 0 }); await rest(); one.close();
page(); await rest(); await rest();
say(server.calls.map((c) => (typeof c.body.data === "string" ? JSON.parse(c.body.data) : c.body.data.content)))""")
    assert got == ["a", "b", {"type": "link", "from": 101, "to": 102}]


def test_a_topic_kept_under_a_topic_kept_goes_to_the_map_in_turn() -> None:
    got = _page("""
const one = page({ away: true }); await rest();
const topic = (content, parent_id) => ({ id: -1, kind: "topic", board_id: 9, parent_id, x: 1, y: 2, data: { content, order: 1 }, _creating: {} });
const top = topic("trunk", 5); one.outbox.keepTopic(top, one.outbox.newKey());
one.outbox.keepTopic(topic("leaf", top.id), one.outbox.newKey()); await rest(); one.close();
page(); await rest(); await rest();
say(server.calls.map((c) => [c.method, c.path, c.body.parent_id ?? null, c.body.text ?? c.body.data.content]))""")
    posts = [row for row in got if row[0] == "POST"]
    assert posts == [["POST", "/whiteboard/boards/9/nodes", 5, "trunk"], ["POST", "/whiteboard/boards/9/nodes", 101, "leaf"]], got
    assert sorted(row[3] for row in got if row[0] == "PUT") == ["leaf", "trunk"], "what the create does not carry (its order, its look) is saved after it"


def test_a_topic_made_with_the_server_gone_has_its_undo_step_once_it_lands() -> None:
    """The recorder leaves a waiting item's step to its landing (whiteboard-undo.js `wbBoardRows`)."""
    got = _page("""
const one = page({ away: true }); await rest();
const row = { id: -1, kind: "topic", board_id: 9, parent_id: null, x: 1, y: 2, data: { content: "trunk" } };
row.id = one.outbox.keepTopic(row, one.outbox.newKey());
one.ctx.window.currentBoardId = 9; one.ctx.wbState = { objects: [row], sketches: [], nodes: [] };
one.away = false; await one.outbox.flush(); await rest();
say(globalThis.steps)""")
    assert got == [{"action": "create", "kind": "object", "id": 101}]


def test_a_change_the_server_fails_on_for_good_is_said_and_left() -> None:
    """Never for ever: after eight faults it stops asking, says so and offers another try; the rest goes on."""
    got = _page("""
const one = page({ away: true }); await rest();
one.move(7, "", 10); one.move(8, "", 20); await rest();
let asked = 0;
server.fail = (c) => (c.path.endsWith("/7") ? (asked++, refusal(500, "boom")) : null);
one.away = false; for (let n = 0; n < 12; n++) await one.outbox.flush();
const before = asked; server.fail = () => null; const said = one.toasts.at(-1); said.more.action[1](); await rest();
say([before, said.text.includes("boom"), said.more.action[0], server.calls.map((c) => c.path.split("/").pop()), one.outbox.size, store.size])""")
    assert got == [8, True, "Try again", ["8", "7"], 0, 0]


def test_a_connection_that_keeps_dropping_is_never_given_up_on() -> None:
    """The health check answered while each write was dropped: eight strokes used the tries up in seconds, and the first
    changes then waited for a click when the connection was back."""
    got = _page("""
const one = page({ away: true }); await rest();
one.move(7, "", 10); await rest();
server.fail = (c) => (c.path === "/health" ? null : new TypeError("dropped"));
one.away = false; for (let n = 0; n < 12; n++) await one.outbox.flush();
const kept = one.outbox.size; server.fail = () => null; await one.outbox.flush(); await rest();
say([kept, server.calls.map((c) => c.path.split("/").pop()), one.outbox.size, one.toasts.filter((t) => t.more?.action?.[0] === "Try again").length])""")
    assert got == [1, ["7"], 0, 0]


def test_a_request_that_only_ever_breaks_does_not_hold_up_the_rest() -> None:
    """A body the connection drops each time answers like a server that is gone, while the server is there."""
    got = _page("""
const one = page({ away: true }); await rest();
one.move(7, "too big", 10); one.move(8, "fine", 20); await rest();
server.fail = (c) => (c.path.endsWith("/7") ? new TypeError("reset") : null);
one.away = false; await one.outbox.flush(); await rest();
say([server.calls.map((c) => c.path.split("/").pop()), one.outbox.size])""")
    assert got == [["8"], 1]


def test_what_was_refused_alike_is_said_once() -> None:
    got = _page("""
const one = page({ away: true }); await rest();
for (const n of [1, 2, 3]) await one.make(`box ${n}`, 4);
server.fail = () => refusal(404, "That board could not be found.");
one.away = false; await one.outbox.flush(); await rest();
const said = one.toasts.filter((t) => t.more?.action);
say([said.length, said[0].text, said[0].more.action[0]])""")
    assert got == [1, "save 3 board changes: That board could not be found. They are kept on this device.", "Copy their words"]


def test_room_for_some_keeps_some_and_says_the_rest_is_here_only() -> None:
    got = _page("""
const one = page({ away: true }); await rest();
one.full = true; await one.make("a"); await one.make("b"); await rest();
const none = [one.kept().length, one.outbox.unsafe];
one.full = 1; one.fire("pagehide"); await rest();
say([none, one.kept().length, one.outbox.unsafe])""")
    assert got == [[0, True], 2, False]


def test_a_private_spaces_changes_leave_memory_when_it_is_shut_and_come_back() -> None:
    got = _page("""
const one = page({ away: true, space: "shed" }); await rest();
await one.make("behind the private lock"); await rest();
one.shut = true; one.space = "home"; one.fire("private-spaces-closed"); await rest(); await rest();
one.away = false; await one.outbox.flush(); await rest();
const shut = [one.outbox.size, server.calls.length, one.kept().length];
one.shut = false; one.fire("private-spaces-open"); await rest(); await rest();
say([shut, server.calls.map((c) => c.space), store.size])""")
    assert got == [[0, 0, 1], ["shed"], 0]


def test_a_private_change_on_its_way_as_its_space_is_shut_leaves_memory_once_its_answer_is_in() -> None:
    """It was passed over for being out, and its words stayed in the page until the next reload."""
    got = _page("""
const one = page({ away: true, space: "shed" }); await rest();
await one.make("behind the private lock"); await rest();
one.away = false; let answer; const real = one.ctx.apiJson;
one.ctx.apiJson = (path, init) => (path.includes("objects") ? new Promise((_, no) => { answer = () => no(refusal(423, "shut", "private_space_locked")); }) : real(path, init));
const pass = one.outbox.flush(); await rest();
one.shut = true; one.fire("private-spaces-closed"); await rest(); answer(); await pass; await rest(); await rest();
const shut = [one.outbox.size, one.kept().length];
one.ctx.apiJson = real; one.shut = false; one.fire("private-spaces-open"); await rest(); await rest();
say([shut, server.calls.filter((c) => c.method === "POST").map((c) => c.space), store.size])""")
    assert got == [[0, 1], ["shed"], 0]


@pytest.mark.parametrize("went, calls", [(True, ["DELETE"]), (False, [])])
def test_a_topic_whose_answer_was_lost_goes_from_the_server_once_deleted(went: bool, calls: list) -> None:
    got = _page("""
const one = page({ away: true }); await rest();
const key = one.outbox.newKey(); if (%s) server.rows.set(key, { id: 55 }); // made there; the answer never came
const row = { kind: "topic", data: { content: "New topic" }, board_id: 5, x: 1, y: 1 };
one.outbox.keepTopic(row, key, %s); await rest(); one.outbox.drop(row); await rest();
one.away = false; await one.outbox.flush(); await rest();
say([server.rows.size, one.outbox.size, store.size, server.calls.map((c) => c.method)])""" % (json.dumps(went), json.dumps(went)))
    assert got == [0, 0, 0, calls]


def test_the_map_says_whether_a_new_topics_create_went_out() -> None:
    body = js_function("whiteboard-map-record.js", "wbMapAdoptProvisional")
    assert body.index("outbox.check(") < body.index("went = true") < body.index("await apiJson(") < body.index("keepTopic(row, key, went)")


def test_nothing_goes_out_while_the_notebook_is_locked() -> None:
    got = _page("""
const one = page({ away: true }); await rest(); await one.make("osprey"); await rest();
one.key = "locked"; one.away = false; await one.outbox.flush(); await rest();
say([server.calls.length, one.outbox.size])""")
    assert got == [0, 1]


def test_what_a_page_of_before_kept_on_its_tab_is_taken_over() -> None:
    got = _page("""
const words = JSON.stringify({ create: true, kind: "object", key: "wb-old", item: { id: "pending-wb-old", kind: "text", data: { content: "old" } }, boardId: 4, space: "work", at: 5 });
tab.set("wb-outbox", JSON.stringify([{ key: "wb-old", sealed: { scope: "vault", ring: "k1", box: Buffer.from(words).toString("base64") } }]));
page(); await rest(); await rest();
say([server.calls.map((c) => [c.body.data.content, c.space, c.body.client_key]), tab.size, store.size])""")
    assert got == [[["old", "work", "wb-old"]], 0, 0]


def test_a_box_thrown_away_while_offline_is_never_sent() -> None:
    """Its create went out once and got no answer, so the server may have it (the read of 2026-12-27): what is kept, and
    sent, is that it goes, by the key it was made under. Not a word of it is in either."""
    got = _page("""
const one = page({ away: true }); await rest();
const item = await one.make("osprey"); await rest(); one.outbox.drop(item); await rest();
const kept = one.kept().map((row) => Buffer.from(row.sealed.box, "base64").toString()).join(" ");
one.close(); page(); await rest(); await rest();
say([kept.includes("osprey"), server.calls.map((c) => [c.method, c.path.split("wb-")[0], c.body]), store.size])""")
    assert got == [False, [["DELETE", "/whiteboard/made/object/", None]], 0]


@pytest.mark.parametrize("closed", ["false", "true"])
def test_a_box_whose_answer_was_lost_does_not_come_back_once_deleted(closed: str) -> None:
    got = _page("""
let one = page(); await rest();
server.lose = () => true; const item = await one.make("osprey"); await rest(); server.lose = null;
const there = server.rows.size;
one.away = true; one.outbox.drop(item); await rest();
if (%s) { one.close(); one = page({ away: true }); await rest(); await rest(); }
one.away = false; await one.outbox.flush(); await rest();
say([there, server.rows.size, one.outbox.size, store.size, server.calls.map((c) => c.method)])""" % closed)
    assert got[:4] == [1, 0, 0, 0] and got[4][-1] == "DELETE", got


def test_a_network_back_in_the_middle_of_a_pass_sends_at_once() -> None:
    """The pass had failed its change already, and the change then waited for the next timer."""
    got = _page("""
const one = page({ away: true }); await rest(); await one.make("osprey"); await rest();
let once = true;
one.away = false; server.fail = (call) => {
  if (call.method === "POST" && once) { once = false; one.outbox.flush(); return new TypeError("Failed to fetch"); }
  return null;
};
await one.outbox.flush(); await rest();
say([server.calls.map((c) => c.method), one.outbox.size])""")
    assert got == [["POST"], 0]


def test_all_spaces_leaves_a_private_spaces_waiting_box_out() -> None:
    got = _page("""
const one = page({ away: true, space: "shed" }); await rest(); await one.make("behind the lock");
one.space = "home"; await one.make("at home"); await rest();
const drawn = (space) => {
  one.space = space; const state = { objects: [], sketches: [], nodes: [] };
  one.outbox.keep(state, null); return state.objects.map((o) => o.data.content); };
say(["all", "shed", "home"].map(drawn))""")
    assert got == [["at home"], ["behind the lock"], ["at home"]]


def test_what_waits_goes_under_the_private_lock_once_its_space_is_made_private() -> None:
    got = _page("""
const one = page({ away: true }); await rest(); await one.make("osprey"); await rest();
const was = one.kept().map((row) => row.sealed.scope);
one.ctx.spacesCache[0].is_private = true; one.fire("space-private"); await rest();
const now = one.kept().map((row) => row.sealed.scope);
one.shut = true; one.fire("private-spaces-closed"); await rest(); await rest();
say([was, now, one.outbox.size, one.kept().length])""")
    assert got == [["vault"], ["space"], 0, 1]


def test_a_waiting_picture_goes_under_the_private_lock_with_its_change() -> None:
    """Security read of 2026-12-27: the change was sealed again, its picture stayed under the key any session has. Also
    for one read back from its row, and when the space was made private in another window (`loadSpaces` says so)."""
    got = _page("""
const locks = () => [...store.values()].map((row) => row.sealed?.scope ?? row.scope);
const one = page({ away: true }); await rest();
const url = one.outbox.keepFile({ name: "osprey.png", bytes: "PIXELS" });
await one.outbox.create("object", { kind: "image", data: { url }, board_id: 4, x: 1, y: 1 }); await rest();
const was = locks(); one.close();
const two = page({ away: true }); await rest(); await rest();
two.ctx.spacesCache[0].is_private = true; two.fire("space-private"); await rest();
say([was, locks(), store.size])""")
    assert got == [["vault", "vault"], ["space", "space"], 2]
    assert 'dispatchEvent(new CustomEvent("space-private"))' in js_function("spaces-find.js", "loadSpaces")


def test_the_offer_to_copy_private_words_goes_when_they_are_shut() -> None:
    got = _page("""
const one = page({ away: true, space: "shed" }); await rest(); await one.make("behind the lock", 4); await rest();
server.fail = () => refusal(422, "no such colour"); one.away = false; await one.outbox.flush(); await rest();
const press = one.toasts.find((t) => t.more?.action?.[0].startsWith("Copy")).more.action[1];
one.shut = true; one.space = "home"; one.fire("private-spaces-closed"); await rest(); await rest();
press(); // held down as it went
say([one.toasts.filter((t) => t.more?.action?.[0].startsWith("Copy")).length, one.copied, one.over])""")
    assert got == [0, [], ["board-words-space"]]


def test_nothing_waits_once_everything_was_deleted() -> None:
    got = _page("""
const one = page({ away: true }); await rest(); await one.make("osprey"); one.move(7, "nest", 3); await rest();
await one.outbox.empty(); await rest();
one.away = false; await one.outbox.flush(); await rest();
say([one.outbox.size, store.size, server.calls.length])""")
    assert got == [0, 0, 0]


def test_words_typed_into_a_box_as_it_landed_go_to_the_row_it_became() -> None:
    got = _page("""
const one = page({ away: true }); await rest();
const item = await one.make("osprey"); await rest();
one.away = false; await one.outbox.flush(); await rest();
item.data = { content: "osprey nest" }; const pending = one.outbox.waiting(item); await rest(); await rest();
say([pending, server.calls.map((c) => [c.method, c.path, c.body.data.content]), one.outbox.size])""")
    assert got == [True, [["POST", "/whiteboard/objects", "osprey"], ["PUT", "/whiteboard/objects/101", "osprey nest"]], 0]


def test_a_move_of_something_deleted_here_since_is_let_go() -> None:
    got = _page("""
const one = page({ away: true }); await rest(); one.move(7, "words", 10); await rest();
one.outbox.forget("object", [7]); await rest(); one.away = false; await one.outbox.flush(); await rest();
say([server.calls.length, one.outbox.size, store.size])""")
    assert got == [0, 0, 0]


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_a_redraw_before_the_board_has_a_surface_does_nothing():
    """Changes held through a sign-in come back on whatever page is open, and asked for a redraw: it threw
    (`wbPlaceSketchBands`, `querySelectorAll` of null)."""
    source = (JS_DIR / "whiteboard-items.js").read_text(encoding="utf-8")
    start = source.index("  function wbScheduleRender() {")
    body = source[start : source.index("\n  }\n", start) + 4]
    script = (
        "let wbRenderQueued = false, wbRenderFrame = 0, asked = 0;\n"
        "const renderWhiteboard = { parts: { phases: {} } }, requestAnimationFrame = () => ++asked;\n"
        "let surface = null;\nconst wbInstances = { layer: () => surface };\n"
        f"{body}\nwbScheduleRender();\nconst before = asked;\nsurface = {{}};\nwbScheduleRender();\n"
        "console.log(JSON.stringify([before, asked]));"
    )
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=True)
    assert json.loads(out.stdout) == [0, 1]
