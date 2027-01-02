"""Source text: its keys, exits and draft lists are named in files that only a Windows desktop runs.

The quick capture window (L-general-711): the tray's New note and the system-wide shortcut open a small always-on-top
window that saves through the Quick note's own path. The window over a fake pywebview; its page, with the scripts it
loads, in Node over a small fake DOM. What needs a real Windows desktop is on the owner's checklist (L-general-4525)."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import threading
import types
from pathlib import Path

import pytest

from tessellate import __main__ as launcher
from tessellate.core import capture_window as cw
from tessellate.core import hotkey, instance_lock, jobs

ROOT = Path(__file__).resolve().parents[1]
HTML = (ROOT / "frontend" / "capture.html").read_text(encoding="utf-8")


class Event:
    def __init__(self) -> None:
        self.handlers: list = []

    def __iadd__(self, handler):
        self.handlers.append(handler)
        return self


class Window:
    def __init__(self, **options) -> None:
        self.options, self.calls, self.scripts = options, [], []
        self.events = types.SimpleNamespace(closing=Event(), closed=Event())

    def show(self) -> None:
        self.calls.append("show")

    def hide(self) -> None:
        self.calls.append("hide")

    def destroy(self) -> None:
        self.calls.append("destroy")

    def evaluate_js(self, script: str) -> None:
        self.scripts.append(script)


class Webview:
    def __init__(self) -> None:
        self.made: list[Window] = []

    def create_window(self, title: str, **options) -> Window:
        self.made.append(Window(title=title, **options))
        return self.made[-1]


@pytest.fixture()
def desk(monkeypatch):
    """The window attached to a fake app whose server answers, the threads run in place."""
    monkeypatch.setattr(jobs, "thread", lambda name, fn, stop=None: fn())
    timers: list = []
    monkeypatch.setattr(jobs, "timer", lambda seconds, fn: timers.append(fn))
    monkeypatch.setattr(instance_lock, "wait_until_answering", lambda port, **_: port == 8123)
    status = types.SimpleNamespace(registered=True)
    presses: list = []
    monkeypatch.setattr(hotkey, "start", lambda action: (presses.append(action), status)[1])
    monkeypatch.setattr(cw, "_active", None)
    webview, main, said = Webview(), Window(), []

    def attach():
        return cw.attach(webview, main, lambda: "http://localhost:8123", new_note=lambda: said.append("note"), open_app=lambda: said.append("app"))

    return types.SimpleNamespace(webview=webview, main=main, said=said, status=status, timers=timers, presses=presses, attach=attach)


def test_it_opens_over_everything_with_the_keyboard_and_is_made_once(desk):
    desk.attach()
    assert cw.show() and cw.show()
    (window,) = desk.webview.made
    assert window.options["on_top"] and window.options["frameless"] and window.options["focus"]
    assert window.options["url"] == "http://localhost:8123/capture.html?window=1"
    assert window.calls == ["show", "show"] and window.scripts == [cw._SHOWN] * 2


def test_the_shortcut_runs_the_trays_new_note_and_the_window_is_made_ahead_of_it(desk):
    desk.attach()
    desk.presses[0]()
    assert desk.said == ["note"]
    assert not desk.webview.made and len(desk.timers) == 1
    desk.timers[0]()
    (window,) = desk.webview.made
    assert window.options["hidden"] and window.calls == []


def test_with_the_shortcut_off_nothing_is_made_until_it_is_asked_for(desk):
    desk.status.registered = False
    desk.attach()
    assert desk.timers == [] and desk.webview.made == []


def test_there_is_none_to_show_before_the_app_answers(desk, monkeypatch):
    monkeypatch.setattr(instance_lock, "wait_until_answering", lambda port, **_: False)
    desk.attach()
    assert cw.show() is False and desk.presses == []


def test_closing_the_app_ends_the_wait_for_it_to_answer(monkeypatch):
    """The shortcut waited 90 s for an app that had already closed (its thread outlived a test on CI)."""
    monkeypatch.setattr(instance_lock, "answers", lambda port, timeout: False)
    monkeypatch.setattr(cw, "_active", None)
    waits = [thread.name for thread in threading.enumerate()].count("capture-shortcut")
    cw.attach(Webview(), Window(), lambda: "http://127.0.0.1:8123", new_note=lambda: None, open_app=lambda: None)
    (thread,) = [t for t in threading.enumerate() if t.name == "capture-shortcut"][waits:]
    cw.shutdown()
    thread.join(10)
    assert not thread.is_alive()


def test_closing_it_only_puts_it_away_and_quitting_ends_it(desk):
    owner = desk.attach()
    cw.show()
    (window,) = desk.webview.made
    assert window.events.closing.handlers[0]() is False
    assert window.calls == ["show", "hide"]
    closed = window.options["js_api"].close()
    assert closed is True and "destroy" not in window.calls
    cw.shutdown()
    assert window.calls[-1] == "destroy" and window.events.closing.handlers[0]() is True
    assert cw.show() is False and owner.window is None


def test_the_app_window_closed_for_good_takes_it_along(desk):
    desk.attach()
    cw.show()
    desk.main.events.closed.handlers[0]()
    assert desk.webview.made[0].calls[-1] == "destroy"


def test_its_page_can_bring_the_app_forward(desk):
    desk.attach()
    cw.show()
    desk.webview.made[0].options["js_api"].open_app()
    assert desk.said == ["app"] and desk.webview.made[0].calls == ["show", "hide"]


def test_new_note_falls_back_to_the_app_window_when_it_cannot_be_made(desk, monkeypatch):
    desk.attach()
    monkeypatch.setattr(launcher, "_focus_window", lambda window: None)
    launcher._tray_new_note(desk.main)
    assert desk.main.calls == [] and len(desk.webview.made) == 1

    def boom(*_args, **_options):
        raise RuntimeError("no web view")

    cw._active.window = None
    desk.webview.create_window = boom
    launcher._tray_new_note(desk.main)
    assert desk.main.calls == ["show"] and "entry-content" in desk.main.scripts[0]


def test_every_exit_closes_it_and_the_shortcut_starts_without_a_tray():
    relaunch = (ROOT / "src/tessellate/launcher_relaunch.py").read_text(encoding="utf-8")
    assert "capture_window.shutdown()" in relaunch.split("def _stop_background_work")[1].split("\ndef ")[0]
    source = (ROOT / "src/tessellate/__main__.py").read_text(encoding="utf-8")
    assert "capture_window.attach(" in source.split("def _run_desktop(")[1].split("\ndef ")[0]
    assert "hotkey" not in source.split("def _start_tray(")[1].split("\ndef ")[0]


def test_the_keys_are_named_in_one_place():
    named = [
        str(path.relative_to(ROOT))
        for path in [*ROOT.glob("src/tessellate/**/*.py"), *ROOT.glob("frontend/**/*.html"), *ROOT.glob("frontend/js/*.js")]
        if hotkey.DEFAULT in path.read_text(encoding="utf-8")
    ]
    assert named == ["src/tessellate/core/config.py"]


# --- the page ------------------------------------------------------------------------

HARNESS = r"""
const vm = require("vm"), fs = require("fs"), { webcrypto } = require("crypto");
const [scripts, native, steps] = JSON.parse(process.argv[1]);
const store = {}, sent = [], channelOut = [], els = {}, said = [];
const server = { up: true, open: true, settings: { new_notes_private: false }, spaces: [{ id: "all", is_private: false }] };
class Emitter {
  constructor() { this.on = {}; }
  addEventListener(name, fn) { (this.on[name] ||= []).push(fn); }
  dispatchEvent(event) { for (const fn of this.on[event.type] || []) fn(event); return !event.defaultPrevented; }
}
function el(id) {
  if (els[id]) return els[id];
  const classes = new Set(["hidden"]), attrs = {}, kids = {};
  const node = Object.assign(new Emitter(), {
    id, value: "", dataset: {}, disabled: false, tagName: "X", children: [],
    classList: { add: (c) => classes.add(c), remove: (c) => classes.delete(c), contains: (c) => classes.has(c), toggle: (c, on) => (on ?? !classes.has(c)) ? classes.add(c) : classes.delete(c) },
    setAttribute: (k, v) => { attrs[k] = String(v); }, getAttribute: (k) => attrs[k] ?? null,
    querySelector: (q) => (kids[q] ||= el(id + q)), append() {}, appendChild(kid) { node.children.push(kid); }, replaceChildren() { node.children.length = 0; },
    focus() { document.activeElement = node; }, setSelectionRange() {}, closest: () => null,
  });
  let text = "";
  Object.defineProperty(node, "textContent", { get: () => text, set: (v) => { text = v; if (id === "capture-status") said.push(v); } });
  return (els[id] = node);
}
const IDS = ["capture-text", "capture-status", "capture-save", "capture-private", "capture-close", "capture-open", "capture-undo"];
const document = Object.assign(new Emitter(), {
  readyState: "complete", body: el("body"), head: el("head"), activeElement: null,
  getElementById: (id) => (IDS.includes(id) ? el(id) : null), createElement: (tag) => { const node = el("made" + Math.random()); node.tagName = tag; return node; },
  createTextNode: (t) => t, querySelector: () => null, querySelectorAll: () => [],
});
const json = (status, body) => ({ ok: status < 300, status, json: async () => body });
async function fetch(path, { method, body } = {}) {
  if (!server.up) throw new TypeError("Failed to fetch");
  if (!server.open) return json(401, { detail: "Locked" });
  if (server.vaultShut && method === "POST" && JSON.parse(body).private) return json(409, { detail: "Unlock private notes first.", code: "private_locked" });
  if (path === "/preferences") return json(200, server.settings);
  if (path === "/spaces") return json(200, server.spaces);
  if (path === "/kept-words/file-key") return json(200, { needed: true, use: "vault", vault: Buffer.alloc(32, 7).toString("base64"), space: null, older: [] });
  if (path === "/entries" && method === "POST") { sent.push(JSON.parse(body)); return json(201, { id: sent.length, filing_state: "pending" }); }
  return json(404, {});
}
const channels = [];
class BroadcastChannel extends Emitter {
  constructor(name) { super(); this.name = name; channels.push(this); }
  postMessage(data) {
    channelOut.push(data);
    if (server.appOpen && data.type === "note-made") setTimeout(() => this.onmessage?.({ data: { type: "note-made-ack", id: data.id } }), 0);
  }
  close() {}
}
const window = new Emitter();
const api = { closed: 0, opened: 0, close() { api.closed += 1; }, open_app() { api.opened += 1; } };
Object.assign(window, {
  window, document, fetch, BroadcastChannel, crypto: webcrypto, console, URLSearchParams, TextEncoder, TextDecoder, atob, btoa, Uint8Array, TypeError, Error,
  setTimeout: (fn, ms) => setTimeout(fn, ms > 600 ? 5 : ms > 400 ? 20 : ms), clearTimeout, setInterval: () => 0, clearInterval() {}, queueMicrotask, structuredClone,
  requestAnimationFrame: (fn) => setTimeout(fn, 0), matchMedia: () => ({ matches: false, addEventListener() {} }), navigator: { onLine: true }, performance,
  location: { search: native ? "?window=1" : "", href: "http://x/", origin: "http://x" }, getComputedStyle: () => ({}),
  localStorage: { getItem: (k) => store[k] ?? null, setItem: (k, v) => { store[k] = String(v); }, removeItem: (k) => { delete store[k]; }, key: (i) => Object.keys(store)[i] ?? null, get length() { return Object.keys(store).length; } },
  CustomEvent: class { constructor(type, init = {}) { this.type = type; this.detail = init.detail; } preventDefault() { this.defaultPrevented = true; } },
  Event: class { constructor(type) { this.type = type; } preventDefault() { this.defaultPrevented = true; } },
  close() { api.closed += 1; }, ...(native ? { pywebview: { api } } : {}),
});
window.globalThis = window;
vm.createContext(window);
const wait = (ms = 60) => new Promise((done) => setTimeout(done, ms));
const box = () => el("capture-text");
const type = (text) => { box().value = text; box().dispatchEvent({ type: "input" }); };
const key = (target, name, more = {}) => target.dispatchEvent({ type: "keydown", key: name, preventDefault() {}, ...more });
const press = (id) => el(id).dispatchEvent({ type: "click", currentTarget: el(id), preventDefault() {} });
const lockFromApp = () => { for (const one of channels) one.dispatchEvent({ type: "message", data: { type: "locked" } }); };
const show = async () => { document.dispatchEvent({ type: "captureshown" }); await wait(); };
const outbox = () => JSON.parse(store.noteOutbox || "[]");
(async () => {
  store.token = "t";
  for (const file of scripts) vm.runInContext(fs.readFileSync("frontend" + file, "utf8"), window, { filename: file });
  await wait();
  const out = await eval(`(async () => { ${steps} })()`);
  console.log(JSON.stringify(out));
  process.exit(0);
})().catch((error) => { console.error(error); process.exit(1); });
"""


def page(steps: str, native: bool = True):
    node = shutil.which("node")
    if not node:
        pytest.skip("needs node")
    scripts = [src for src in re.findall(r'<script src="([^"?]+)', HTML) if "theme-boot" not in src]
    run = subprocess.run([node, "-e", HARNESS, json.dumps([scripts, native, steps])], capture_output=True, text=True, timeout=60, cwd=ROOT)
    assert run.returncode == 0, run.stderr
    return json.loads(run.stdout)


def test_enter_saves_the_way_the_quick_note_does_says_so_and_closes():
    out = page("""server.appOpen = true; type("buy oats #shopping"); key(box(), "Enter"); await wait(150);
      return { sent, said, closed: api.closed, left: box().value, draft: store.captureWindowDraft, focus: document.activeElement === box() };""")
    (note,) = out["sent"]
    assert note["content"] == "buy oats #shopping" and note["defer_filing"] and note["inline_tags"] and note["client_key"]
    assert "Saved." in out["said"] and out["closed"] == 1 and out["left"] == "" and "draft" not in out and out["focus"]


def test_a_private_note_while_private_notes_are_locked_offers_the_way_to_the_app():
    """The window cannot ask for the password: it says why, keeps the words, and has the button to the place that can."""
    out = page("""server.vaultShut = true; press("capture-private"); type("gate code"); key(box(), "Enter"); await wait(150);
      const kept = box().value, status = el("capture-status").textContent, door = !el("capture-open").classList.contains("hidden");
      server.vaultShut = false; key(box(), "Enter"); await wait(150);
      return { kept, status, door, after: !el("capture-open").classList.contains("hidden"), sent: sent.map((n) => n.private) };""")
    assert out == {"kept": "gate code", "status": "Unlock private notes first.", "door": True, "after": False, "sent": [True]}


def test_shift_enter_is_a_new_line_not_a_save():
    assert page("""type("one"); key(box(), "Enter", { shiftKey: true }); await wait(); return sent;""") == []


def test_escape_closes_and_the_words_are_there_the_next_time():
    out = page("""type("half a thought"); key(document, "Escape"); await wait(); const away = box().value;
      await show(); return { closed: api.closed, away, back: box().value, status: el("capture-status").textContent };""")
    assert out == {"closed": 1, "away": "", "back": "half a thought", "status": "Your unsaved words are back."}


def test_a_note_is_held_on_this_device_while_the_server_is_gone():
    out = page("""server.up = false; type("offline words"); key(box(), "Enter"); await wait(150);
      return { sent, held: outbox(), said, left: box().value };""")
    assert out["sent"] == [] and out["left"] == ""
    #: A held note is never sent under All: what All makes goes into the default space, and it says so.
    assert out["held"][0]["content"] == "offline words" and out["held"][0]["held_space"] == "default"
    assert any(line.startswith("Saved on this device") for line in out["said"])


def test_a_private_note_is_sent_private_and_neither_held_nor_kept_in_the_clear():
    out = page("""press("capture-private"); type("the safe is behind the clock"); await wait();
      const draft = JSON.stringify(store); key(document, "Escape"); await wait(); await show();
      const back = box().value, stillPrivate = el("capture-private").getAttribute("aria-pressed");
      server.up = false; key(box(), "Enter"); await wait(150); const held = JSON.stringify(store), rows = outbox().length;
      server.up = true; await show(); press("capture-private"); type("another private one"); key(box(), "Enter"); await wait(150);
      return { draft, back, stillPrivate, held, rows, sent };""")
    assert "clock" not in out["draft"] and "sealedWords" in out["draft"]
    assert out["back"] == "the safe is behind the clock" and out["stillPrivate"] == "true"
    assert out["rows"] == 1 and "clock" not in out["held"]
    assert out["sent"][0]["private"] is True


def test_a_lock_empties_it_and_a_locked_notebook_takes_no_note():
    out = page("""press("capture-private"); type("not for the lock screen"); await wait(); server.open = false; lockFromApp(); await wait();
      const shut = box().value; await show(); const shown = box().value, status = el("capture-status").textContent, door = !el("capture-open").classList.contains("hidden");
      type("typed while locked"); key(box(), "Enter"); await wait(150); const kept = box().value;
      press("capture-open"); box().value = ""; server.open = true; await show(); await wait();
      return { shut, shown, status, door, kept, clear: JSON.stringify(store).includes("typed while"), sent, opened: api.opened, back: box().value };""")
    assert out["shut"] == out["shown"] == "" and "locked" in out["status"] and out["door"]
    assert out["kept"] == "typed while locked" and not out["clear"] and out["sent"] == [] and out["opened"] == 1
    assert out["back"] == "not for the lock screen"


def test_in_the_browser_with_no_app_window_it_stays_and_offers_the_undo():
    out = page("""type("from the command"); key(box(), "Enter"); await wait(200);
      return { sent: sent.length, closed: api.closed, undo: el("capture-undo").children.length };""", native=False)
    assert out == {"sent": 1, "closed": 0, "undo": 1}


def test_its_draft_is_sealed_at_a_lock_and_can_be_cleared():
    js = ROOT / "frontend" / "js"
    for name, listing in (("vault-unlock.js", "KEPT_TEXT_KEYS"), ("browser-kept.js", "DRAFTS")):
        listed = re.search(rf"const {listing} = \[(.*?)\];", (js / name).read_text(encoding="utf-8")).group(1)
        assert '"captureWindowDraft"' in listed, name
