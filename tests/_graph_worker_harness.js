// Runs frontend/js/graph-worker.js outside a browser, for tests/test_graph_look.py.
//
// The worker is a classic script that talks through `self.onmessage` and
// `postMessage`, schedules itself with `setTimeout` and loads the vendored d3
// with `importScripts`. A `vm` context with those four stubbed runs it for
// real: the same file, the same d3, a fixed number of ticks, no browser.
//
//   node tests/_graph_worker_harness.js <scenario.json>   (JSON on stdin also works)
//
// The scenario is {nodes:[{id,group,r}], edges:[{source,target,kind,reason}],
// params:{}, world:{...}, ticks:N}; the answer is {positions:{id:[x,y]}} after
// N ticks, and the alpha the first posted tick carried (`warm: true` asks
// the worker to step a fresh layout before its first post, INBOX 738). Deterministic: d3's initial layout is a phyllotaxis spiral and the
// forces use no random source here.
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const root = path.resolve(__dirname, "..", "frontend");
const scenario = JSON.parse(fs.readFileSync(process.argv[2] || 0, "utf8"));

//: `clockStep` (ms a call) swaps the wall clock for a counter, so the untangle budgets
//: (`workNow`, `UNTANGLE_MS`) buy the same work on a loaded machine as on an idle one.
let fakeNow = 1e12;
const clock = scenario.clockStep
  ? class extends Date {
      static now() {
        return (fakeNow += scenario.clockStep);
      }
    }
  : Date;
const timers = [];
const sent = [];
const sandbox = {
  console,
  Math,
  Date: clock,
  Float32Array,
  Map,
  Set,
  setTimeout: (fn) => {
    timers.push(fn);
    return timers.length;
  },
  clearTimeout: () => {},
  // d3-timer arms these when a simulation is built; the worker stops that
  // timer at once and drives every tick itself, so they never need to fire.
  setInterval: () => 0,
  clearInterval: () => {},
  performance: { now: () => clock.now() },
  postMessage: (message) => sent.push(message),
};
sandbox.self = sandbox;
vm.createContext(sandbox);
sandbox.importScripts = (url) => {
  const file = path.join(root, url.replace(/^\//, ""));
  vm.runInContext(fs.readFileSync(file, "utf8"), sandbox, { filename: file });
};
vm.runInContext(fs.readFileSync(path.join(root, "js", "graph-worker.js"), "utf8"), sandbox, {
  filename: "graph-worker.js",
});

process.on("uncaughtException", (error) => {
  // d3 is one minified line, so the default report is a screenful of it.
  process.stderr.write(`${error.name}: ${error.message}\n`);
  process.exit(1);
});

const world = scenario.world || { left: -900, top: -900, right: 900, bottom: 900, aspect: 0.5 };
sandbox.onmessage({
  data: {
    type: "init",
    epoch: 1,
    nodes: scenario.nodes.map((n) => ({ id: n.id, r: n.r || 8, group: n.group || "", x: n.x, y: n.y })),
    edges: scenario.edges,
    params: scenario.params || { gravity: 50, spread: 50, lengthByScore: true, groupBy: true, orbit: true },
    world,
    // `alpha: 0` with `x`/`y` on every note is a restored layout (G6).
    alpha: scenario.alpha == null ? 1 : scenario.alpha,
    warm: scenario.warm === true,
    intro: scenario.intro === true,
    bloom: scenario.bloom === true,
  },
});
// `settleCap` runs the settle with an already-passed cap (the branch that skips the passes and goes straight to the cleanup), as a slow machine does.
let settled = null;
if (scenario.settleCap) {
  settled = vm.runInContext("(() => { try { simulation.alpha(0); return String(settleUntangled(Date.now() + 1e5, 0, 1)); } catch (e) { return 'error: ' + e.message; } })()", sandbox);
}
let last = null;
let firstAlpha = null;
// A restored layout answers inside `init`, before any timer runs.
const early = sent.filter((m) => m.type === "tick").pop();
if (early) {
  last = Array.from(early.positions);
  firstAlpha = early.alpha;
}
const ended = () => sent.some((m) => m.type === "end");
let endedAt = ended() ? 0 : null;
// The warm-up's playback (INBOX 775): the `frame` it posts, and how many
// ticks were playback and from what heat the first one came.
let framed = sent.some((m) => m.type === "frame");
let introTicks = 0;
let firstIntroAlpha = null;
//: The settle out of sight (`pending`) runs in time slices that post nothing
//: but the frame, so its turns are not counted as ticks; it ends itself
//: (`PENDING_MAX_MS`), so this loop is bounded.
const pendingOn = () => vm.runInContext("pending.on", sandbox);
for (let i = 0; i < (scenario.ticks || 300) && timers.length; i++) {
  while (timers.length && pendingOn() && !sent.some((m) => m.type === "tick")) timers.shift()();
  if (!timers.length) break;
  timers.shift()();
  if (sent.some((m) => m.type === "frame")) framed = true;
  for (const m of sent) {
    if (m.type !== "tick" || !m.intro) continue;
    introTicks += 1;
    if (firstIntroAlpha === null) firstIntroAlpha = m.alpha;
  }
  if (endedAt === null && ended()) endedAt = i + 1;
  const tick = sent.filter((m) => m.type === "tick").pop();
  if (tick) last = Array.from(tick.positions);
  if (tick && firstAlpha === null) firstAlpha = tick.alpha;
  // the main thread hands each buffer back; do the same so the pool never starves
  sent.length = 0;
  sandbox.onmessage({ data: { type: "recycle", buffer: new Float32Array(scenario.nodes.length * 2).buffer } });
}
//: `drags: [{id, dx, dy}]`, once the map is at rest: each note carried and let go, then left to settle.
for (const d of scenario.drags || []) {
  const send = (phase, x, y) => sandbox.onmessage({ data: { type: "drag", phase, id: d.id, x, y } });
  const turns = (n) => {
    for (let i = 0; i < n && timers.length; i++) {
      timers.shift()();
      const tick = sent.filter((m) => m.type === "tick").pop();
      if (tick) last = Array.from(tick.positions);
      sent.length = 0;
      sandbox.onmessage({ data: { type: "recycle", buffer: new Float32Array(scenario.nodes.length * 2).buffer } });
    }
  };
  const at = scenario.nodes.findIndex((n) => n.id === d.id);
  const [x, y] = [last[at * 2], last[at * 2 + 1]];
  send("start", x, y);
  for (let step = 1; step <= 10; step++) {
    send("move", x + (d.dx * step) / 10, y + (d.dy * step) / 10);
    turns(1);
  }
  send("end", x + d.dx, y + d.dy);
  turns(600);
}
const positions = {};
scenario.nodes.forEach((n, i) => {
  positions[n.id] = [last[i * 2], last[i * 2 + 1]];
});
const untangled = vm.runInContext("({ total: untangle.total, gain: untangle.gain, passes: untangle.passes })", sandbox);
process.stdout.write(JSON.stringify({ untangled, positions, firstAlpha, framed, introTicks, firstIntroAlpha, settled, endedAt }));
