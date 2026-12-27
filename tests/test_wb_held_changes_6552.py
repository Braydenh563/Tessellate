"""Board changes held while the app is away (L-general-6552, the findings of the 2026-12-27 review).

The page's own outbox (whiteboard-instances.js) in node, with a stand-in for the seal and the server: what is sent
where, what rests readable in this tab's storage, and what the person is told. The real seal and the real server are
driven by tests/test_wb_offline_outbox.py.
"""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")

PAGE = r"""
const vm = require("vm"), fs = require("fs");
const code = fs.readFileSync(process.argv[1], "utf8");
const store = new Map();   // this tab's sessionStorage, kept across a reload (a new page())
const server = { calls: [], fail: () => null, ids: 100 };
const rest = () => new Promise((done) => setTimeout(done, 20));
const say = (v) => console.log(JSON.stringify(v));
function page(state = {}) {
  const heard = {}, hear = (t, f) => (heard[t] ||= []).push(f);
  const p = { space: "home", key: "open", full: false, toasts: [], ...state };
  p.fire = (t, e = {}) => { for (const f of heard[t] || []) f({ type: t, ...e }); };
  const lock = () => (p.space === "shed" ? "space" : "vault");
  const seal = (scope) => async (text) => ({ scope: scope || lock(), box: Buffer.from(text).toString("base64") });
  const keep = {
    seal: async (text, scope) => (p.key === "open" ? seal(scope)(text) : null),
    sealer: (scope) => (p.key === "open" ? seal(scope) : null),
    unseal: async (s) => (p.key === "open" && !(p.shut && s.scope === "space") ? Buffer.from(s.box, "base64").toString() : null),
    scope: async () => lock(),
  };
  const kind = (base) => ({ list: base + "s", base: "/whiteboard/" + base + "s", payload: (d) => ({ data: d.data, kind: d.kind, board_id: d.board_id, x: d.x, y: d.y }) });
  const ctx = {
    console, URL, Buffer, structuredClone, JSON,
    setTimeout: (f, ms) => (ms > 1000 ? 0 : setTimeout(f, ms || 0)), clearTimeout,
    window: { addEventListener: hear, currentBoardId: null },
    document: { addEventListener: hear, dispatchEvent: (e) => p.fire(e.type, e), querySelectorAll: () => [],
      getElementById: (id) => (id === "lock-overlay" ? { classList: { contains: () => p.key !== "locked" } } : null) },
    sessionStorage: {
      getItem: (k) => store.get(k) ?? null, removeItem: (k) => store.delete(k),
      setItem: (k, v) => { if (p.full) throw new Error("QuotaExceededError"); store.set(k, String(v)); },
    },
    ensureModule: async () => true, heldFilesKeep: keep, activeSpaceId: () => p.space,
    spacesCache: [{ id: "home" }, { id: "work" }, { id: "shed", is_private: true }],
    api: { later: (e) => !e.status || Boolean(e.isLockout) || e.status >= 500 || e.status === 429 },
    apiJson: async (path, init = {}) => {
      const space = init.headers?.["X-Workspace-ID"] ?? p.space;
      const body = init.body ? JSON.parse(init.body) : null;
      const call = { method: init.method || "GET", path, space, body, held: init.headers?.["X-Held-For"] };
      const error = p.away ? new TypeError("Failed to fetch") : server.fail(call);
      if (error) throw error;
      server.calls.push(call);
      return call.method === "POST" ? { ...body, id: ++server.ids } : { ...body };
    },
    WB_KIND_INFO: { object: kind("object"), sketch: kind("sketch"), node: kind("node") },
    wbZoom: {}, wbState: null, wbPushUndo() {}, wbRemapUndoIds() {}, wbScheduleRender() {}, wbIsLinkSketch: () => false,
    refreshEntries: async () => {}, toast: (text, error, more) => p.toasts.push({ text, more }), dismissToast() {},
    voiceLine: (a, b, c) => `${b}: ${c}`, recordBrowserLog() {}, copyToClipboard() {},
  };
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
  p.atRest = () => [...store.values()].join(" ");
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


def test_a_held_change_keeps_its_space_through_a_reload() -> None:
    got = _page("""
const one = page({ away: true }); await rest();
await one.make("made at home"); await rest();
const two = page({ space: "work" }); await rest(); await rest();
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
const two = page({ space: "all" }); await rest(); await rest();
say([seen, rests, server.calls.map((c) => c.body.data.content)])""")
    assert got == [[False, False, False, False], True, ["osprey eggs"]]


def test_a_private_spaces_words_are_sealed_under_its_own_lock() -> None:
    got = _page("""
const one = page({ away: true, space: "shed" }); await rest();
await one.make("osprey nest"); await rest();
say([JSON.parse(store.get("wb-outbox")).map((row) => row.sealed.scope), one.atRest().includes("osprey")])""")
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
const two = page({ key: "locked" }); await rest(); await rest();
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
say(JSON.parse(store.get("wb-outbox")).map((r) => r.sealed.scope))""")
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
const kept = [one.outbox.size, JSON.parse(store.get("wb-outbox")).length];
const two = page({ away: true }); await rest(); await rest();
const after = two.outbox.size;
for (const t of two.toasts.filter((t) => t.more?.action?.[0] === "Discard it")) t.more.action[1]();
for (const t of two.toasts.filter((t) => t.more?.action?.[0] === "Copy its words")) t.more.action[1]();
for (const t of two.toasts.filter((t) => t.more?.action?.[0] === "Discard it")) t.more.action[1]();
await rest();
say([kept, after, two.outbox.size, store.get("wb-outbox") ?? null])""")
    assert got == [[2, 2], 2, 0, None]


def test_a_change_that_waits_for_the_private_unlock_is_said():
    got = _page("""
const one = page({ away: true, space: "shed" }); await rest();
await one.make("behind the private lock"); await rest();
const two = page({ away: true, shut: true }); await rest(); await rest();
two.fire("server-back"); await rest();
say(two.toasts.map((t) => t.text))""")
    assert got == ["1 board change kept on this tab waits for your private spaces to be unlocked."]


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
