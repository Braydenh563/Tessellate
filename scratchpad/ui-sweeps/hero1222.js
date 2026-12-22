// The Dashboard banner: a three-row menu with no scrollbar, the pattern's rows behind its own words, one step
// between lines, the clock on the greeting's baseline and a logo near the height of its words.
// SCRATCH=<dir> BASE=<url> node scratchpad/ui-sweeps/hero1222.js
const { boot } = require("./lib.js");
(async () => {
  const o = await boot({ viewport: { width: 1440, height: 900 } });
  const page = o.page || o;
  const pattern = { id: 1, kind: "topic", text: "Exercise came up four times", short: "Exercise came up four times", slots: { subject: "exercise" }, key: "x" };
  await page.route("**/insights/patterns*", (route) => route.fulfill({ json: { patterns: [pattern] } }));
  await page.reload({ waitUntil: "domcontentloaded" });
  await page.waitForTimeout(5000);
  const open = async (opener) => {
    await page.click(opener);
    await page.waitForTimeout(400);
    const seen = await page.evaluate(() => {
      const menu = [...document.querySelectorAll(".action-menu:not(.hidden)")].find((el) => el.offsetHeight);
      return { rows: [...menu.querySelectorAll(".menu-item")].filter((n) => n.offsetHeight).map((n) => n.innerText.trim()), scrolls: menu.scrollHeight > menu.clientHeight + 1 };
    });
    await page.keyboard.press("Escape");
    await page.waitForTimeout(200);
    return { ...seen, back: await page.evaluate((to) => document.activeElement === document.querySelector(to), opener) };
  };
  const menu = await open("#dash-hero .kebab-opener");
  const pat = await open("#dash-hero .dash-pattern-ask");
  const got = await page.evaluate(() => {
    const base = (el) => {
      const probe = document.createElement("span");
      probe.className = "hero1222-probe";
      el.prepend(probe);
      Object.assign(probe.style, { display: "inline-block", width: "0", height: "0" });
      const at = probe.getBoundingClientRect().bottom;
      probe.remove();
      return at;
    };
    const lines = [...document.querySelectorAll(".dash-fact, .dash-submessage")].filter((el) => el.offsetHeight);
    return {
      openers: document.querySelectorAll("#dash-hero .kebab-opener").length,
      clockOff: Math.abs(base(document.querySelector(".dash-clock-time")) - base(document.querySelector(".dash-greeting"))),
      styles: new Set(lines.map((el) => getComputedStyle(el).fontSize + getComputedStyle(el).color)).size,
      share: document.querySelector("#dash-hero-emblem").offsetHeight / document.querySelector(".dash-hero-text").offsetHeight,
    };
  });
  console.log(JSON.stringify({ menu, pat, ...got }));
  if (process.env.SHOT) await page.screenshot({ path: process.env.SHOT, clip: { x: 0, y: 0, width: 1000, height: 640 } });
  const ok = menu.rows.length === 3 && !menu.scrolls && menu.back && pat.rows.some((r) => /not right/i.test(r)) && !pat.scrolls && pat.back
    && got.openers === 1 && got.clockOff < 1 && got.styles === 1 && got.share > 0.8 && got.share <= 1.35;
  console.log(ok ? "OK" : "FAIL");
  process.exit(ok ? 0 : 1);
})();
