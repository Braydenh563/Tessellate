// The quick sketch against INBOX 620 (the owner: "can you also improve and
// modernise the quick sketch a little more as well?? it is already mostly
// fine, maybe a bit more of a gap below the top row title and close button").
// Prints the numbers and one line per finding; exit 1 on any. SHOT=1 writes
// the card.
//
//   head     the gap from the head row (title, close) to the toolbar at least
//            16px (12 at 390)
//   toolbar  quiet: the `.dock` recipe (its edge is the recipe's), no drawn rule
//            between its groups
//   one row  at 1440, the toolbar on one row
//   page     its share of the dialog (2026-12-22, "better shown ... redesigned somewhat"): at least 75% at 1940x1180,
//            60 at 1440x900 and at 390 (55.8, 57.6 and 22.7 before)
//   targets  every control in the pad 32px or more, 44 on touch, and none outside the dialog
//   Yours    the kept colours are the size of the others, and pointing at one moves nothing
//
//   BASE=http://127.0.0.1:8794 VIEWPORT=390x844 THEME=dark node sketch620.js
const { boot } = require("./lib.js");
const [vw, vh] = (process.env.VIEWPORT || "1440x900").split("x").map(Number);
const touch = vw < 600;
(async () => {
  const { page, browser, OUT } = await boot({ viewport: { width: vw, height: vh }, ...(touch ? { hasTouch: true, isMobile: true } : {}) });
  const errs = [];
  page.on("pageerror", (e) => errs.push(String(e).slice(0, 160)));
  await page.evaluate(() => switchTab("notes"));
  await page.waitForTimeout(1000);
  await page.evaluate(() => { localStorage.setItem("sketch-pad-recent", '["#884422","#12ab9f"]'); openSketch(); });
  await page.waitForTimeout(1200);
  const m = await page.evaluate(() => {
    const r = (e) => e.getBoundingClientRect();
    const cs = (e) => getComputedStyle(e);
    const clear = (c) => /rgba\(\d+, \d+, \d+, 0\)|transparent/.test(c);
    const card = document.getElementById("sketch-card");
    const head = card.querySelector(".dialog-head");
    //: The pad was rebuilt (sketch-pad.js): the toolbar is the `.dock` recipe, `.sp-bar`, its
    //: groups its direct children. Its edge is the dock recipe's own (CLAUDE.md order 11), so
    //: the edge check below went with the rebuild; the gap, the rules and the one row stay.
    const bar = card.querySelector(".sp-bar");
    const sections = [...bar.children].filter((s) => s.checkVisibility());
    const rules = sections.filter((s) => ["Left", "Right"].some((k) => parseFloat(cs(s)[`border${k}Width`]) > 0 && !clear(cs(s)[`border${k}Color`]))).length;
    const label = null;
    const barEdge = ["Top", "Bottom", "Left", "Right"].some((k) => parseFloat(cs(bar)[`border${k}Width`]) > 0 && !clear(cs(bar)[`border${k}Color`]));
    return {
      gap: Math.round(r(bar).top - r(head).bottom),
      headH: Math.round(r(head).height),
      bar: { edge: barEdge, bg: cs(bar).backgroundColor, cardBg: cs(card).backgroundColor, h: Math.round(r(bar).height),
        rows: new Set(sections.map((s) => Math.round(r(s).top / 8))).size },
      rules,
      label: label ? { size: parseFloat(cs(label).fontSize), color: cs(label).color, transform: cs(label).textTransform, weight: cs(label).fontWeight } : null,
      share: (() => { const c = r(card), p = r(card.querySelector(".sp-stage")); return +((100 * p.width * p.height) / (c.width * c.height)).toFixed(1); })(),
      muted: cs(document.body).getPropertyValue("--muted").trim(),
      sw: document.documentElement.scrollWidth - document.documentElement.clientWidth,
    };
  });
  const f = [];
  //: The colours: on the bar, or on a phone in the panel it opens.
  const targets = () => page.evaluate((floor) => {
    const card = document.getElementById("sketch-card").getBoundingClientRect();
    const out = [];
    for (const e of document.querySelectorAll("#sketch-card .sp-root button, #sketch-card.sp-root button")) {
      if (e.matches(".panel-grip, [aria-label='Move or resize this panel']")) continue; // every dialog's own grip
      const b = e.getBoundingClientRect();
      if (!e.checkVisibility({ visibilityProperty: true }) || !b.width) continue;
      const name = e.getAttribute("aria-label") || e.textContent.trim() || e.className;
      if (b.width < floor - 0.5 || b.height < floor - 0.5) out.push(`${name} ${Math.round(b.width)}x${Math.round(b.height)}`);
      if (b.left < card.left - 1 || b.right > card.right + 1 || b.bottom > card.bottom + 1) out.push(`${name} outside the dialog`);
    }
    return out;
  }, touch ? 44 : 32);
  f.push(...(await targets()));
  if (touch) {
    await page.tap("[data-sp=style-toggle]");
    await page.waitForTimeout(200);
    f.push(...(await targets()));
  }
  const places = () => page.evaluate(() => [...document.querySelectorAll(".sp-palette .sp-swatch, .sp-place, .sp-yours .sp-swatch, .sp-add, .sp-actions button")].map((e) => { const b = e.getBoundingClientRect(); return [b.x, b.y, b.width, b.height].map(Math.round).join(); }));
  const kept = await page.locator(".sp-yours .sp-swatch").count();
  const sizes = await page.evaluate(() => [...new Set([...document.querySelectorAll(".sp-swatch")].map((e) => { const b = e.getBoundingClientRect(); return `${Math.round(b.width)}x${Math.round(b.height)}`; }))]);
  const before = await places();
  await page.locator(".sp-yours .sp-swatch").first().hover();
  await page.waitForTimeout(150);
  if (kept !== 2) f.push(`${kept} kept colours, not 2`);
  if (sizes.length !== 1) f.push(`colours in ${sizes.join(" and ")}`);
  if (JSON.stringify(before) !== JSON.stringify(await places())) f.push("pointing at a kept colour moves something");
  const least = touch ? 60 : vw >= 1900 ? 75 : vw >= 1440 ? 60 : 50;
  if (m.share < least) f.push(`the page is ${m.share}% of the dialog, under ${least}`);
  if (m.gap < (touch ? 12 : 16)) f.push(`head to toolbar ${m.gap}px`);
  if (m.rules) f.push(`${m.rules} drawn rules between groups`);
  if (vw >= 1440 && m.bar.rows > 1) f.push(`toolbar on ${m.bar.rows} rows`);
  if (m.sw > 0) f.push(`page scrolls sideways ${m.sw}`);
  if (errs.length) f.push(`page errors ${errs}`);
  console.log(JSON.stringify({ viewport: `${vw}x${vh}`, theme: process.env.THEME || "light", ...m }));
  console.log(`sketch620 ${vw} ${process.env.THEME || "light"}: ${f.length} findings${f.length ? "\n  " + f.join("\n  ") : ""}`);
  if (process.env.SHOT) await page.locator("#sketch-card").screenshot({ path: `${OUT}/sketch620-${vw}-${process.env.THEME || "light"}.png` });
  await browser.close();
  process.exit(f.length ? 1 : 0);
})();
