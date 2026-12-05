// About facts grid (L-ui-modernisation-36): tile columns and heights at 1440 and 390.
const { boot } = require("./lib.js");
(async () => {
  for (const [w, h] of [[1440, 900], [390, 844]]) {
    const { browser, page } = await boot({ viewport: { width: w, height: h } });
    await page.evaluate(() => openSettingsModal("about"));
    await page.waitForTimeout(2500);
    const out = await page.evaluate(() => {
      const tiles = [...document.querySelectorAll(".about-fact")].map((t) => { const r = t.getBoundingClientRect(); return { x: Math.round(r.x), y: Math.round(r.y), w: Math.round(r.width), h: Math.round(r.height), dt: t.querySelector("dt").textContent, dd: t.querySelector("dd").textContent.slice(0, 40) }; });
      return { cols: new Set(tiles.map((t) => t.x)).size, tiles };
    });
    console.log(w, JSON.stringify(out));
    await browser.close();
  }
})();
