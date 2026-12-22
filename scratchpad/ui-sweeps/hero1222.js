// The Dashboard banner has one menu, with the pattern's rows in it, and a logo near the height of its words.
// SCRATCH=<dir> BASE=<url> node scratchpad/ui-sweeps/hero1222.js
const { boot } = require("./lib.js");
(async () => {
  const o = await boot({ viewport: { width: 1440, height: 900 } });
  const page = o.page || o;
  const pattern = { id: 1, kind: "topic", text: "Exercise came up four times", short: "Exercise came up four times", slots: { subject: "exercise" }, key: "x" };
  await page.route("**/insights/patterns*", (route) => route.fulfill({ json: { patterns: [pattern] } }));
  await page.reload({ waitUntil: "domcontentloaded" });
  await page.waitForTimeout(5000);
  await page.click("#dash-hero .kebab-opener");
  await page.waitForTimeout(400);
  const got = await page.evaluate(() => ({
    menus: document.querySelectorAll("#dash-hero .kebab-opener").length,
    rows: [...document.querySelectorAll("#dash-hero .action-menu > *, body > .action-menu:not(.hidden) > *")].map((n) => n.innerText.trim()).filter(Boolean),
    share: document.querySelector("#dash-hero-emblem").offsetHeight / document.querySelector(".dash-hero-text").offsetHeight,
  }));
  console.log(JSON.stringify(got));
  if (process.env.SHOT) await page.screenshot({ path: process.env.SHOT, clip: { x: 0, y: 0, width: 1000, height: 640 } });
  const ok = got.menus === 1 && got.rows.some((r) => /not right/i.test(r)) && got.share > 0.6;
  console.log(ok ? "OK" : "FAIL");
  process.exit(ok ? 0 : 1);
})();
