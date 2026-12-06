const { boot } = require('./lib.js');
(async () => {
  for (const vp of [{ width: 1440, height: 900 }, { width: 390, height: 844 }]) {
    const { browser, page } = await boot({ viewport: vp });
    await page.evaluate(() => openSettingsModal("models"));
    await page.waitForTimeout(2500);
    console.log(vp.width, JSON.stringify(await page.evaluate(() => {
      const el = document.getElementById('ollama-status');
      const cs = getComputedStyle(el), bf = getComputedStyle(el, '::before');
      const range = document.createRange(); range.selectNodeContents(el);
      const rects = [...range.getClientRects()].map(r => Math.round(r.left * 10) / 10);
      const lines = new Set([...range.getClientRects()].map(r => Math.round(r.top))).size;
      return { text: el.textContent.slice(0, 60), cls: el.className, padStart: cs.paddingLeft, indent: cs.textIndent, dot: bf.width, firstLeft: Math.min(...rects), box: el.getBoundingClientRect().left, lines, h: el.getBoundingClientRect().height };
    })));
    await browser.close();
  }
})();
