// L-ui-modernisation-19 sweep: the Appearance panel's leftovers, measured. Run:
//   SCRATCH=<dir> node scratchpad/ui-sweeps/appearance-leftovers.js   (server from serve.sh 8781 <dir>)
// Prints one JSON object; every check names its number. Exit 1 when one fails.
const { boot } = require("./lib.js");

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

(async () => {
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
})();
