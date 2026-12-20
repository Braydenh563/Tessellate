// W34: "Template map at 390 px frames at 0.24 zoom with pills below handle size" (blindfix-1031).
// New map, pick the first template, then measure the zoom, the topic text as drawn and the add handles.
// BASE=http://127.0.0.1:8785 node w34-template-map.js
const { run } = require("./w34-common.js");
run("template-map", async (page, ok, w) => {
  await page.click('[data-tab="library"]');
  await page.waitForTimeout(600);
  await page.click('[data-target="library-view-whiteboard"]');
  await page.waitForTimeout(900);
  await page.evaluate(() => document.getElementById("wb-boards-new-map").click());
  await page.waitForTimeout(2500);
  const btn = await page.$("#wb-map-template-row button");
  ok("a template button is offered", !!btn);
  if (!btn) return;
  await btn.click();
  await page.waitForTimeout(2500);
  const m = await page.evaluate(() => {
    const c = document.getElementById("whiteboard-container");
    const k = d3.zoomTransform(c).k;
    const nodes = [...document.querySelectorAll(".wb-map-node")].filter((e) => e.getBoundingClientRect().width);
    const cr = c.getBoundingClientRect();
    const texts = nodes.map((n) => parseFloat(getComputedStyle(n.querySelector(".wb-map-text, .wb-text, [contenteditable]") || n).fontSize) * k);
    const inside = nodes.filter((n) => { const r = n.getBoundingClientRect(); return r.left >= cr.left - 1 && r.right <= cr.right + 1; }).length;
    return { k: +k.toFixed(3), n: nodes.length, minText: +Math.min(...texts).toFixed(1), inside };
  });
  ok("template drew topics", m.n > 3, `${m.n} topics`);
  ok("zoom reads as text (>= 0.5)", m.k >= 0.5, `k ${m.k}`);
  // Not part of the W34 claim (zoom and handles); the smallest drawn topic text is reported, not gated.
  console.log(`INFO  template-map @${w}  smallest topic text drawn ${m.minText}px`);
  // select the root so its handles show
  await page.evaluate(() => document.querySelector(".wb-map-node")?.click());
  await page.waitForTimeout(500);
  const h = await page.evaluate(() => [...document.querySelectorAll(".wb-map-actions > button")].map((b) => { const r = b.getBoundingClientRect(); return { w: Math.round(r.width), h: Math.round(r.height) }; }).filter((r) => r.w));
  ok("add handles drawn", h.length > 0, `${h.length}`);
  if (h.length) ok("every handle >= 24px both ways", h.every((r) => r.w >= 24 && r.h >= 24), `min ${Math.min(...h.map((r) => r.w))}x${Math.min(...h.map((r) => r.h))}`);
});
