// The lag budget per tab (UI_MODERNISATION_PLAN, lag 1415 (6)): a tab press
// answers within 100 ms (Event Timing: press to the next paint) and no frame
// in the 1.5 s after it runs over 50 ms of script (long animation frames,
// `blockingDuration`), with no page error. Each tab is pressed twice, cold
// then warm three times; the budget is held on the warm presses' median (a
// cold press fetches the tab's bundle, which the boot budget lints own, and
// headless software paint swings one press by 70 ms: Graph measured 72 to
// 160 with layout 2 ms and style 12) and the cold one is printed.
//   BASE=http://127.0.0.1:8781 node scratchpad/ui-sweeps/lagbudget.js
// INPUT_MS and FRAME_MS override the budget; CPU=4 throttles (owner-machine
// stand-in, report only).
const { boot } = require("./lib.js");
const TABS = ["dashboard", "notes", "library", "chat", "graph", "timeline", "reminders"];
const INPUT_MS = Number(process.env.INPUT_MS || 100);
const FRAME_MS = Number(process.env.FRAME_MS || 50);

async function press(page, tab) {
  await page.evaluate(() => { window.__lb = { ev: 0, frame: 0 }; });
  await page.click(`#tab-btn-${tab}`);
  await page.waitForTimeout(1500);
  return page.evaluate(() => window.__lb);
}

(async () => {
  const { browser, page } = await boot({ viewport: { width: 1440, height: 900 } });
  const errors = [];
  page.on("pageerror", (e) => errors.push(String(e).slice(0, 160)));
  await page.waitForTimeout(2500);
  if (process.env.CPU) await (await page.context().newCDPSession(page)).send("Emulation.setCPUThrottlingRate", { rate: Number(process.env.CPU) });
  await page.evaluate(() => {
    window.__lb = { ev: 0, frame: 0 };
    new PerformanceObserver((l) => l.getEntries().forEach((e) => {
      if (e.name === "click" || e.name === "pointerup" || e.name === "pointerdown") window.__lb.ev = Math.max(window.__lb.ev, e.duration);
    })).observe({ type: "event", durationThreshold: 16 });
    new PerformanceObserver((l) => l.getEntries().forEach((e) => {
      window.__lb.frame = Math.max(window.__lb.frame, e.blockingDuration || 0);
    })).observe({ type: "long-animation-frame" });
  });
  let fails = 0;
  for (const tab of TABS) {
    const back = tab === "dashboard" ? "notes" : "dashboard";
    const cold = await press(page, tab);
    const presses = [];
    for (let i = 0; i < 3; i++) {
      await press(page, back);
      presses.push(await press(page, tab));
    }
    const mid = (k) => presses.map((x) => x[k]).sort((a, b) => a - b)[1];
    const warm = { ev: mid("ev"), frame: mid("frame") };
    const ok = warm.ev <= INPUT_MS && warm.frame <= FRAME_MS;
    if (!ok) fails += 1;
    console.log(`${ok ? "PASS" : "FAIL"}  ${tab}: warm input ${Math.round(warm.ev)} ms, blocking ${Math.round(warm.frame)} ms (cold ${Math.round(cold.ev)} / ${Math.round(cold.frame)})`);
    await press(page, back);
  }
  if (errors.length) { fails += 1; console.log(`FAIL  page errors: ${errors.join(" | ")}`); } else console.log("PASS  no page errors");
  console.log(`${TABS.length + 1 - fails}/${TABS.length + 1}`);
  await browser.close();
  process.exit(fails ? 1 : 0);
})();
