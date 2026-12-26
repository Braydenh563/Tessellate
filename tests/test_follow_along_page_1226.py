"""Follow along's page, run as shipped: follow-along.js and the clocks (utility-tools.js) together in node, over a
small stand-in for the DOM and a clock the test turns by hand."""

import json
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")

HARNESS = r"""
const vm = require("vm"), fs = require("fs");
let now = 1000000, focused = null, chimes = 0;
const sheets = [], fetches = [], stored = new Map(Object.entries(__STORED__)), ticks = new Set(), heard = {};
class El {
  constructor(tag) { Object.assign(this, { tagName: tag, className: "", textContent: "", children: [], parent: null, attrs: {}, dataset: {},
    on: {}, disabled: false, title: "", value: "", style: {}, scrollTop: 0, id: "" }); }
  append(...kids) { for (const kid of kids) { if (!(kid instanceof El)) continue; kid.remove(); kid.parent = this; this.children.push(kid); } }
  appendChild(kid) { this.append(kid); }
  add(kid) { this.append(kid); }
  after() {}
  remove() { if (this.parent) this.parent.children.splice(this.parent.children.indexOf(this), 1); this.parent = null; }
  replaceChildren(...kids) { for (const kid of [...this.children]) kid.remove(); this.append(...kids); }
  get isConnected() { return this === body || Boolean(this.parent?.isConnected); }
  contains(other) { return other === this || this.children.some((kid) => kid.contains(other)); }
  get classList() {
    const all = () => new Set(this.className.split(" ").filter(Boolean));
    const put = (name, on) => { const set = all(); set[on ? "add" : "delete"](name); this.className = [...set].join(" "); };
    return { add: (name) => put(name, true), remove: (name) => put(name, false), toggle: (name, on) => put(name, on ?? !all().has(name)),
    contains: (name) => all().has(name) };
  }
  setAttribute(k, v) { this.attrs[k] = String(v); }
  getAttribute(k) { return this.attrs[k]; }
  removeAttribute(k) { delete this.attrs[k]; }
  addEventListener(type, fn) { (this.on[type] ||= []).push(fn); }
  fire(type, event = {}) { for (const fn of this.on[type] || []) fn({ target: this, preventDefault() {}, ...event }); }
  focus() { if (!this.disabled) focused = this; }
  press() { if (this.disabled) return; this.focus(); this.fire("click"); }
  closest() { return null; }
  all() { return [this, ...this.children.flatMap((kid) => kid.all())]; }
  querySelectorAll(sel) { return this.all().filter((el) => el.classList.contains(sel.slice(1))); }
  querySelector() { return null; }
}
const body = new El("body");
const chip = new El("button");
const document = {
  body, visibilityState: "visible", createElement: (tag) => new El(tag), getElementById: () => null,
  get activeElement() { return focused?.isConnected && !focused.disabled ? focused : body; },
  addEventListener: (type, fn) => (heard[type] ||= []).push(fn), removeEventListener() {},
  dispatch: (type) => (heard[type] || []).forEach((fn) => fn()),
};
const smallButton = (text, title, onClick) => { const b = new El("button"); b.textContent = text; b.title = title; b.addEventListener("click", onClick); return b; };
const box = {
  document, navigator: {}, console, setTimeout: () => 0, clearTimeout() {}, Option: function (text, value) { const o = new El("option");
    o.textContent = text; o.value = value; return o; },
  Date: class extends Date { static now() { return now; } },
  $: (id) => (id === "lock-overlay" ? null : chip), prefsCache: {}, performance: { now: () => now },
  prefs: { json: (k, d) => (stored.has(k) ? JSON.parse(stored.get(k)) : d), setJSON: (k, v) => stored.set(k, JSON.stringify(v)), set: (k,
    v) => stored.set(k, String(v)),
    get: (k, d) => (stored.has(k) ? stored.get(k) : d), has: (k) => stored.has(k), remove: (k) => stored.delete(k) },
  secondTick: { add: (fn) => ticks.add(fn), remove: (fn) => ticks.delete(fn) },
  smallButton, setLabel: (el, text) => { el.textContent = text; },
  toast() {}, toastAction() {}, offerUndo() {}, notify() {}, askNotificationPermission() {}, focusChime: () => chimes++,
  openSheet({ build, onClose }) {
    const card = new El("div");
    body.append(card);
    const close = () => { card.remove(); onClose(); };
    sheets.push({ card, close });
    build(card, close);
  },
  ensureModule: Object.assign(() => Promise.resolve(), { follow: {} }),
  fullEntry: () => new Promise((resolve) => fetches.push(resolve)),
  stripFrontmatter: (t) => t, renderMarkdown: (el, t) => { el.textContent = t; }, renderInlineMarkdown: (el, t) => { el.textContent = t; },
  noteNamePlain: (t) => String(t).split("\n")[0], clipText: (t) => t, speakText() {}, speakNatural() {}, voiceLine: () => "",
};
box.window = box;
vm.createContext(box);
for (const file of ["utility-tools.js", "follow-along.js"]) vm.runInContext(fs.readFileSync(__DIR__ + "/" + file, "utf8"), box);
const settle = () => new Promise((resolve) => setImmediate(resolve));
const open = async (content) => {
  box.ensureModule.follow.open("note", 1);
  fetches.shift()({ content, title: "Bread" });
  await settle(); await settle();
  return sheets.at(-1)?.card;
};
const tick = (seconds = 1) => { for (let i = 0; i < seconds; i++) { now += 1000; for (const fn of [...ticks]) fn(); } };
const found = (name) => sheets.at(-1).card.querySelectorAll("." + name)[0];
const timers = () => found("follow-timers").children;
const next = () => found("follow-go");
const back = () => found("follow-foot").children[0];
const clocks = () => box.utilityOps.clocks;
(async () => { __BODY__ })();
"""

STEPS = "1. Rest for 10 minutes, then 2 minutes.\n2. Shape it.\n3. Bake."


def run(body: str, stored: dict | None = None):
    script = HARNESS.replace("__STORED__", json.dumps(stored or {})).replace("__DIR__", json.dumps(str(JS_DIR)))
    script = script.replace("__BODY__", body.replace("STEPS", json.dumps(STEPS)))
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout.strip().splitlines()[-1])


@pytest.mark.parametrize("lock", ["notebook-purged", "private-spaces-closed"])
def test_a_lock_while_the_note_is_still_coming_shows_no_page(lock):
    got = run(f"""
      box.ensureModule.follow.open("note", 1);
      document.dispatch("{lock}");
      fetches.shift()({{ content: STEPS, title: "Bread" }});
      await settle();
      const shown = sheets.length;
      await open(STEPS);
      console.log(JSON.stringify([shown, sheets.length]));
    """)
    assert got == [0, 1], "nothing over the lock screen, and the next open still works"


def test_a_minute_more_leaves_the_timer_with_its_step():
    got = run("""
      await open(STEPS);
      timers()[0].press();
      box.utilityOps.addMinute(clocks()[0]);
      tick();
      const running = timers()[0].textContent;
      const other = timers()[1].textContent;
      timers()[0].press();
      console.log(JSON.stringify([running, other, clocks().length, stored.get("utility-clocks") || null]));
    """)
    assert got[0].startswith("ph:stop 10:5"), got
    assert got[1] == "ph:timer Start 2 min"
    assert got[2] == 0, "the press stops it, it does not start a second"


def test_after_a_reload_the_longer_timer_is_still_the_steps():
    kept = run("""
      await open(STEPS);
      timers()[0].press();
      box.utilityOps.addMinute(clocks()[0]);
      console.log(JSON.stringify(Object.fromEntries(stored)));
    """)
    got = run("await open(STEPS); tick(); console.log(JSON.stringify([clocks().length, timers()[0].textContent]));", kept)
    assert got[0] == 1 and got[1].startswith("ph:stop 10:5"), got


def test_back_to_the_first_page_and_a_foot_chip_leave_the_keyboard_on_next():
    got = run("""
      await open(STEPS);
      timers()[0].press();
      next().press();
      back().press();
      const atFirst = [back().disabled, document.activeElement === next()];
      next().press();
      tick();
      found("follow-others").children[0].press();
      console.log(JSON.stringify([...atFirst, document.activeElement === next()]));
    """)
    assert got == [True, True, True]


def test_a_timer_that_ended_long_ago_does_not_ring_when_the_page_is_opened():
    got = run("""
      await open(STEPS);
      timers()[1].press();
      sheets.at(-1).close();
      now += 3600 * 1000;
      tick();
      const before = chimes;
      await open(STEPS);
      tick(70);
      console.log(JSON.stringify([chimes - before, timers()[1].textContent]));
    """)
    assert got == [0, "ph:bell-ringing 2 min is up"]


def test_a_timer_that_has_just_ended_rings_for_the_rest_of_its_minute():
    got = run("""
      await open(STEPS);
      timers()[1].press();
      tick(120);
      const atEnd = chimes;
      tick(120);
      console.log(JSON.stringify(chimes - atEnd));
    """)
    assert got == 6
