// CPU budgets on one reference speed, shared by map-cpu-measure.js and budget-measure.js.
//
// A CPU millisecond is worth what the core is: four CI runs of one commit range
// (2026-12-22) read the map's open to painted at 500 topics as 445, 704, 782 and
// 1043 ms, and every other figure moved with it. As Lighthouse does, a fixed loop
// is timed first (thread CPU from a trace, so a busy neighbour does not count) and
// the CDP throttle rate is set from it, so the throttled page runs at
// `base` times slower than one reference machine whatever it is running on:
//     rate = base x REF_LOOP_MS / loop,  figure = tdur / rate x REF_LOOP_MS / loop
// (which is tdur / base; the long form also holds if a host is so slow that the
// rate stops at 1). Chrome's throttle is linear: the loop read 16, 32, 61 and
// 119 ms at rates 1, 2, 4 and 8.
//
// **The reference** is the median CI runner of those four runs, open 743 ms. CI
// printed no loop figure, so it is taken from a machine that read the same open
// (727 ms) and looped in REF_LOOP_MS. That machine's pan, zoom and drag figures
// were 1.4 to 1.8 times the median CI runner's, so on the reference every budget
// is at least as strict as it was on that runner. No limit moved up.
//
// TESSELLATE_E2E_OUTER_THROTTLE=2 makes this machine read twice as slow (the loop
// and the measured work both run under the extra throttle): the way to check that
// two speeds give one verdict. It exercises the loop and the compensation; only a
// different CPU (CI's) shows the rest.
//
// No imports, like the files that load it.

const REF_LOOP_MS = 40;

// Integer and allocation work, the mix a render pass is made of.
function loop() {
  let a = 0;
  const kept = [];
  for (let i = 0; i < 8e6; i++) {
    a = (a + Math.imul(i, 2654435761)) | 0;
    if ((i & 63) === 0) kept.push({ i, key: "n" + i });
  }
  return a + kept.length;
}

// The renderer main thread's tasks while `gesture` runs, from a CDP trace.
async function traceTasks(cdp, gesture) {
  const events = [];
  const onData = (d) => events.push(...d.value);
  cdp.on("Tracing.dataCollected", onData);
  const done = new Promise((r) => cdp.once("Tracing.tracingComplete", r));
  await cdp.send("Tracing.start", { categories: "devtools.timeline,disabled-by-default-devtools.timeline", transferMode: "ReportEvents" });
  let value;
  try {
    value = await gesture();
  } finally {
    await cdp.send("Tracing.end");
    await done;
    cdp.off("Tracing.dataCollected", onData);
  }
  // A trace covers every renderer of the browser; the page under test is the busy one.
  let own = [];
  let most = -1;
  for (const main of events.filter((e) => e.name === "thread_name" && e.args && e.args.name === "CrRendererMain")) {
    const its = events.filter((e) => e.ph === "X" && e.pid === main.pid && e.tid === main.tid);
    const cpu = its.reduce((a, e) => a + (e.name === "RunTask" ? e.tdur || 0 : 0), 0);
    if (cpu > most) { most = cpu; own = its; }
  }
  return { value, events: own };
}

// Times the loop on a blank page of `page`'s browser (nothing of the app's runs
// beside it) and returns the throttle to set and the conversion back.
// `base` is the slowdown the budget is read at, over the reference machine.
async function calibrate(page, { base = 1, outer = Number(process.env.TESSELLATE_E2E_OUTER_THROTTLE) || 1, runs = 7 } = {}) {
  const blank = await page.context().newPage();
  const seen = [];
  try {
    const cdp = await blank.context().newCDPSession(blank);
    await cdp.send("Emulation.setCPUThrottlingRate", { rate: outer });
    for (let i = 0; i < runs; i++) {
      const { events } = await traceTasks(cdp, () => blank.evaluate(loop));
      seen.push(Math.max(0, ...events.filter((e) => e.name === "RunTask").map((e) => e.tdur / 1000)));
    }
  } finally {
    await blank.close();
  }
  await page.bringToFront();
  const loopMs = [...seen].sort((a, b) => a - b)[Math.floor(seen.length / 2)];
  const scale = REF_LOOP_MS / loopMs;
  const rate = Math.max(1, base * scale);
  console.log(`cpu calibration: loop ${loopMs.toFixed(1)} ms (reference ${REF_LOOP_MS}), base ${base}, throttle rate ${rate.toFixed(2)}${outer === 1 ? "" : `, outer ${outer}`}`);
  return {
    loopMs, scale, base, rate,
    // What to pass to Emulation.setCPUThrottlingRate while measuring.
    throttle: rate * outer,
    // A trace duration (µs) read under that throttle, in reference ms at base 1.
    ms: (us) => (us / 1000 / rate) * scale,
  };
}

module.exports = { calibrate, traceTasks, REF_LOOP_MS };
