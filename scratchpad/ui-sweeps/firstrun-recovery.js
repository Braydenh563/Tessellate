// L451: the first-run acts after setting a password. Fresh data dir each run:
//   rm -rf D && bash scratchpad/ui-sweeps/serve.sh 8782 D; BASE=http://127.0.0.1:8782 MODE=walk|skip node firstrun-recovery.js
// walk: read to the recovery slide, press "Make a recovery key" (or not: MAKE=0), finish; skip: Skip on the first card.
// Prints each act (welcome, recovery dialog) in the order they appeared.
const { chromium } = require("/opt/node22/lib/node_modules/playwright");
const BASE = process.env.BASE || "http://127.0.0.1:8782";
const MODE = process.env.MODE || "walk";
const MAKE = process.env.MAKE !== "0";
(async () => {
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
})();
