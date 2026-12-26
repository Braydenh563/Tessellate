"""Source text: avatars-work.js, ndjson-read.js and lag-watch.js are browser scripts with no module system, so node runs them from their text; the lag rows' wiring is checked as text.

L-ui-modernisation-390: every piece of work the companion is shown doing ends.

The owner's lag log, idle on the dashboard after an Ask: `atlasTailFrame` at 37 to 56 calls a second and 78 animations
on `#nm-buddy`. avatars-work.js watches `fetch` and holds `nmb-think` or `nmb-reading` (the tail loop's `resting()`
refuses both) until each request it saw ends. Reproduced headless with a streamed answer faked one line a chunk: an
Ask whose stream carried the server's `error` or `stopped` line held `nmb-think.nmb-reading`, 107 to 109 animations
and 11 to 15 tail callbacks per 5 s for good, and every later Ask then ended into "thinking" again; a save whose
filing nobody polled, or whose poll was refused, held `nmb-reading` and up to 130 tail callbacks per 5 s.

The real files run in node: avatars-work.js with its kit stubbed and a fake clock, ndjson-read.js as the app loads it.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

JS = Path(__file__).resolve().parent.parent / "frontend" / "js"
pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node is not available")

HARNESS = r"""
const vm = require("vm");
const fs = require("fs");
const [work, ndjson] = process.argv.slice(1).map((p) => fs.readFileSync(p, "utf8"));
const said = [];
let now = 0;
const timers = [];
const setTimeout = (fn, ms = 0) => (timers.push({ fn, at: now + ms, id: timers.length + 1 }), timers.length);
const clearTimeout = (id) => { const t = timers.find((x) => x.id === id); if (t) t.fn = null; };
const advance = (ms) => {
  now += ms;
  for (const t of timers) if (t.fn && t.at <= now) { const f = t.fn; t.fn = null; f(); }
};
const buddy = { dataset: { seed: "Atlas" }, classList: { add() {}, remove() {}, toggle() {}, contains: () => false } };
const kit = {
  nmb: {},
  NAME_MARK_BUDDY_ACTS: { read: { poses: [] } },
  isAtlasSeed: () => true,
  nameMarkBuddyStill: () => true,
  nameMarkBuddyCue: (cue) => said.push(`cue ${cue}`),
};
const K = new Proxy(kit, { get: (t, k) => (k in t ? t[k] : () => {}) });
const enc = new TextEncoder();
const lines = (events) => {
  let i = 0;
  return new ReadableStream({ pull(c) { if (i < events.length) c.enqueue(enc.encode(JSON.stringify(events[i++]) + "\n")); else c.close(); } });
};
const answers = {
  "POST /entries": () => new Response(JSON.stringify({ id: "e1", filing_state: "pending" }), { status: 200 }),
  "POST /entries#2": () => new Response(JSON.stringify({ id: "e2", filing_state: "pending" }), { status: 200 }),
  "GET /entries/e2/filing": () => new Response("{}", { status: 404 }),
  "POST /chat/stream": () => new Response(lines([{ type: "answer", delta: "Part" }, { type: "error", message: "stopped early" }, { type: "why" }, { type: "done" }]), { status: 200 }),
};
let saves = 0;
const ctx = {
  AvatarKit: K, document: { getElementById: () => buddy, addEventListener() {} }, location: { href: "http://app/" },
  URL, Response, ReadableStream, TextDecoder, setTimeout, clearTimeout, console,
  setAtlasMood: (mood) => said.push(`mood ${mood}`),
  recordBrowserLog: () => {},
  fetch: (input, init = {}) => {
    const method = init.method || "GET";
    let key = `${method} ${input}`;
    if (key === "POST /entries" && saves++) key += "#2";
    return Promise.resolve(answers[key]());
  },
};
ctx.window = ctx;
vm.createContext(ctx);
vm.runInContext(work, ctx);
ctx.api = () => {};
vm.runInContext(ndjson, ctx);
const settle = () => new Promise((r) => setImmediate(r));
const take = async (label, run) => {
  said.length = 0;
  await run();
  for (let i = 0; i < 10; i += 1) await settle();
  return [label, said.slice()];
};
(async () => {
  const out = [];
  // A save whose filing nobody polls.
  out.push(await take("unpolled save", () => ctx.window.fetch("/entries", { method: "POST" })));
  out.push(await take("19 s later", () => advance(19000)));
  out.push(await take("21 s later", () => advance(2000)));
  // A save whose poll is refused (the note deleted).
  out.push(await take("second save", () => ctx.window.fetch("/entries", { method: "POST" })));
  out.push(await take("refused poll", () => ctx.window.fetch("/entries/e2/filing")));
  // An Ask whose stream carries the server's error line, then more lines.
  out.push(await take("errored ask", async () => {
    const response = await ctx.window.fetch("/chat/stream", { method: "POST" });
    await ctx.api.ndjson(response, (e) => { if (e.type === "error") throw new Error(e.message); }).catch(() => {});
  }));
  console.log(JSON.stringify(out));
})();
"""


def _run() -> dict:
    out = subprocess.run(
        ["node", "-e", HARNESS, str(JS / "avatars-work.js"), str(JS / "ndjson-read.js")],
        capture_output=True, text=True, timeout=30, check=True,
    ).stdout
    return dict(json.loads(out))


def test_a_filing_nobody_polls_lapses_after_its_lease():
    said = _run()
    assert "mood thinking" in said["unpolled save"]
    assert "cue rest" not in said["19 s later"], "the lease is past the poll's longest gap"
    assert "cue rest" in said["21 s later"], "an unpolled filing held nmb-reading and the tail loop for good"


def test_a_refused_filing_poll_ends_the_filing():
    said = _run()
    assert "mood thinking" in said["second save"]
    assert "cue rest" in said["refused poll"] and "mood confused" in said["refused poll"]


def test_an_ask_whose_handler_throws_ends_its_work_as_a_failure():
    said = _run()
    assert "cue think" in said["errored ask"]
    assert said["errored ask"][-2:] == ["cue rest", "cue shrug"], said["errored ask"]


LAG_HARNESS = r"""
const src = process.argv[1];
const start = src.indexOf("function lagBuddy()");
const body = src.slice(start, src.indexOf("\n  }\n", start) + 4);
const tail = { dataset: { atlTail: "live" } };
const buddy = { classList: ["nm-buddy-atlas", "nmb-think", "nmb-reading"], matches: () => false, querySelector: () => tail };
const document = { getElementById: () => buddy };
eval(body);
console.log(lagBuddy());
"""


def test_the_lag_rows_carry_the_companions_class_and_tail_state():
    """The owner's next log names the state that held the loop: the frame-loop, idle and long-frame rows end with it.
    Source text: a row is written after three seconds of a loop, by a watch that is a closure no test can call."""
    text = (JS / "lag-watch.js").read_text(encoding="utf-8")
    out = subprocess.run(["node", "-e", LAG_HARNESS, text], capture_output=True, text=True, timeout=30, check=True).stdout.strip()
    assert out == "; companion: nmb-think.nmb-reading, tail live"
    assert "of every second)${lagRafWhy(owner)}${lagBuddy()}" in text and "animations: ${I.anims()}${lagBuddy()}" in text
    assert 'lagNote("frame", e.duration, cause && cause + lagBuddy()' in text
