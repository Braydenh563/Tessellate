// L-general-877: the companion's bubble never sits over text. BASE=http://127.0.0.1:8794 node scratchpad/ui-sweeps/saybubble877.js
const { boot } = require('./lib.js');
(async () => {
  const { browser, page } = await boot();
  await page.evaluate(() => { prefs.set('avatar-buddy', 'atlas'); syncNameMarkBuddy(); });
  await page.waitForTimeout(3000);
  for (const [w, h] of [[1440, 900], [360, 780]]) {
    await page.setViewportSize({ width: w, height: h });
    await page.waitForTimeout(800);
    const r = await page.evaluate(async () => {
      const b = document.getElementById('nm-buddy');
      if (!b) return 'no buddy';
      const out = [];
      // Walk the figure over the page's text blocks and say a line at each.
      const spots = [...document.querySelectorAll('h1,h2,h3,p,li,.card,button')].filter((e) => { const q = e.getBoundingClientRect(); return q.width > 40 && q.height > 10 && q.top > 120 && q.bottom < innerHeight - 20; }).slice(0, 12);
      for (const el of spots) {
        const q = el.getBoundingClientRect();
        b.style.right = 'auto'; b.style.bottom = 'auto'; b.style.left = '0px'; b.style.top = '0px'; const o = b.getBoundingClientRect(); b.style.left = `${q.left + 20 - o.left}px`; b.style.top = `${q.top + 10 - o.top}px`;
        nameMarkSay(b, 'All is well, nothing to report today.', 5000);
        await new Promise((res) => setTimeout(res, 120));
        const bub = b.querySelector('.nm-say');
        if (!bub) continue;
        const side = bub.dataset.side || 'above';
        const covered = nameMarkSayCovered(bub);
        bub.dataset.side = '';
        delete bub.dataset.side;
        const base = nameMarkSayCovered(bub);
        const bq = b.getBoundingClientRect(); out.push([side, covered, base, Math.round(bq.left), Math.round(bq.top), Math.round(q.left), Math.round(q.top)]);
        bub.remove();
      }
      return out;
    });
    console.log(w, JSON.stringify(r));
  }
  await browser.close();
})();
