// Two sweeps from the ui-modernisation lane (2026-12-05), one file. Server from serve.sh, then:
//   SWEEP=appearance SCRATCH=<dir> node lane-e.js
//     L-ui-modernisation-19: the Appearance panel's leftovers measured (panel fits at three viewports, deep link
//     and Settings search land in the panel, peek ground alpha, theme-button door); exit 1 when one fails.
//   SWEEP=firstrun BASE=http://127.0.0.1:8782 MODE=walk|skip MAKE=0|1 node lane-e.js
//     L451: fresh data dir each run; prints the first-run acts in order (walk: welcome, recovery slide, key
//     dialog on Make; skip: welcome, then the recovery offer dialog).
const { boot } = require("./lib.js");
const { chromium } = require("/opt/node22/lib/node_modules/playwright");
const SWEEP_NAME = process.env.SWEEP || "appearance";

async function panelFits(viewport) {
  const { browser, page } = await boot({ viewport });
  await page.evaluate(() => openAppearancePanel());
  await page.waitForTimeout(2200);
  const box = await page.evaluate(() => {
    const r = document.getElementById("appearance-panel").getBoundingClientRect();
    return { top: Math.round(r.top), bottom: Math.round(r.bottom), vh: innerHeight };
  });
  await browser.close();
  return { ...box, fits: box.top >= 0 && box.bottom <= box.vh };
}

async function appearance() {
  const out = { height: {} };
  for (const [name, viewport] of [["1440x900", { width: 1440, height: 900 }], ["1280x720", { width: 1280, height: 720 }], ["390x844", { width: 390, height: 844 }]]) {
    out.height[name] = await panelFits(viewport);
  }
  const { browser, page } = await boot();
  await page.evaluate(() => openAppearancePanel("theme"));
  await page.waitForTimeout(2200);
  const ringed = () => page.evaluate(() => {
    const ring = document.querySelector(".feature-reveal");
    const body = document.querySelector(".appearance-panel-body");
    const r = ring?.getBoundingClientRect(), b = body.getBoundingClientRect();
    return { settingsOpen: !document.getElementById("settings-modal").classList.contains("hidden"), ring: ring?.id || ring?.className.toString().slice(0, 30) || null, inView: !!r && r.top >= b.top && r.bottom <= b.bottom };
  });
  await page.evaluate(() => openSettingsModal("appearance", "progress-motion-row"));
  await page.waitForTimeout(700);
  out.deepLink = await ringed();
  await page.evaluate(async () => { document.querySelector(".feature-reveal")?.classList.remove("feature-reveal"); document.querySelector(".appearance-panel-body").scrollTop = 0; await openSettingsModal("general"); });
  await page.waitForTimeout(800);
  await page.evaluate(() => { const s = document.getElementById("settings-search"); s.focus(); s.value = "motion"; s.dispatchEvent(new Event("input", { bubbles: true })); });
  await page.waitForTimeout(1500);
  out.searchHits = await page.evaluate(() => [...document.querySelectorAll("#settings-results .settings-result")].filter((e) => /Appearance/.test(e.textContent)).length);
  await page.evaluate(() => [...document.querySelectorAll("#settings-results .settings-result")].find((e) => /Appearance/.test(e.textContent))?.click());
  await page.waitForTimeout(900);
  out.searchLand = await ringed();
  out.door = await page.evaluate(() => document.getElementById("theme-btn").title);
  await page.evaluate(() => [...document.querySelectorAll("#appearance-panel button")].find((b) => /Peek/.test(b.textContent)).click());
  await page.waitForTimeout(400);
  out.peek = await page.evaluate(() => {
    const p = document.getElementById("appearance-panel");
    const alpha = Number((getComputedStyle(p).backgroundColor.match(/\/\s*([\d.]+)\)/) || [0, 1])[1]);
    let wide = 0;
    for (const e of p.querySelectorAll(".setting-row, .settings-group, details, .appearance-strip")) {
      const m = getComputedStyle(e).backgroundColor.match(/\/\s*([\d.]+)\)|rgba\([^)]*,\s*([\d.]+)\)/);
      if (m && Number(m[1] || m[2]) > 0.5) wide++;
    }
    return { groundAlpha: alpha, opaqueGroupSurfaces: wide };
  });
  await browser.close();
  const ok = Object.values(out.height).every((h) => h.fits) && out.deepLink.ring && out.deepLink.inView && !out.deepLink.settingsOpen
    && out.searchHits > 0 && out.searchLand.ring && !out.searchLand.settingsOpen && /Right-click/.test(out.door) && out.peek.groundAlpha < 0.3;
  console.log(JSON.stringify({ ok, ...out }, null, 1));
  process.exit(ok ? 0 : 1);
}
const BASE = process.env.BASE || "http://127.0.0.1:8782";
const MODE = process.env.MODE || "walk";
const MAKE = process.env.MAKE !== "0";
async function firstRun() {
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const page = await ctx.newPage();
  await page.goto(BASE + "/", { waitUntil: "domcontentloaded" });
  await page.waitForSelector("#lock-password", { state: "visible", timeout: 20000 });
  await page.waitForTimeout(800);
  await page.fill("#lock-password", "testpassword123");
  await page.click("#lock-submit");
  const acts = [];
  const seen = () => page.evaluate(() => ({
    welcome: !document.getElementById("onboarding-overlay").classList.contains("hidden"),
    title: document.getElementById("onboarding-title").textContent,
    dialog: !!document.querySelector("dialog[open]#recovery-key-dialog"),
    offer: !document.getElementById("recovery-key-offer")?.classList.contains("hidden") && !!document.querySelector("dialog[open]#recovery-key-dialog"),
    keyShown: !document.getElementById("recovery-key-show")?.classList.contains("hidden") && !!document.querySelector("dialog[open]#recovery-key-dialog"),
  }));
  const log = (what) => { acts.push(what); };
  let s;
  for (let i = 0; i < 40; i++) { await page.waitForTimeout(500); s = await seen(); if (s.welcome) break; }
  log("welcome:" + s.title);
  if (MODE === "skip") await page.click("#onboarding-skip");
  else {
    for (let i = 0; i < 6; i++) {
      s = await seen();
      if (/recovery/i.test(s.title)) {
        log("slide:" + s.title);
        if (MAKE) { await page.click("#onboarding-actions button"); await page.waitForTimeout(1500); s = await seen(); log("key dialog:" + s.keyShown); await page.click("#recovery-key-done").catch(() => {}); await page.waitForTimeout(500); }
      }
      if (/preferences/i.test(s.title)) break;
      await page.click("#onboarding-next"); await page.waitForTimeout(600);
    }
    await page.click("#onboarding-skip").catch(() => {});
  }
  await page.waitForTimeout(6000);
  s = await seen();
  log("after the welcome: offer dialog " + s.offer);
  console.log(JSON.stringify(acts));
  await browser.close();
}

(SWEEP_NAME === "firstrun" ? firstRun : appearance)();
