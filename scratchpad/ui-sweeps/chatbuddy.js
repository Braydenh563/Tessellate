// Lane CB: does the companion (#nm-buddy) cover the chat composer's controls?
// WIDTHS=1960,1440 BUDDY=atlas node scratchpad/ui-sweeps/chatbuddy.js
const { boot } = require('./lib.js');
(async () => {
  for (const W of (process.env.WIDTHS || '1960,1440,1100,900').split(',').map(Number)) {
    const { browser, page } = await boot({ viewport: { width: W, height: Number(process.env.H) || 1000 }, buddy: process.env.BUDDY || 'atlas' });
    await page.evaluate(() => document.querySelector('[data-tab="chat"]')?.click());
    await page.waitForTimeout(4000);
    for (let i = 0; i < (Number(process.env.SAMPLES) || 1); i++) {
    if (i) await page.waitForTimeout(3000);
    const r = await page.evaluate(() => {
      const box = (e) => { const b = e.getBoundingClientRect(); return [b.left, b.top, b.right, b.bottom].map(Math.round); };
      const buddy = document.getElementById('nm-buddy'), dock = document.querySelector('.chat-dock');
      if (!buddy || !dock) return { buddy: !!buddy, dock: !!dock };
      const b = buddy.getBoundingClientRect();
      const covered = [...dock.querySelectorAll('button, select, textarea, .select-opener')].filter((c) => {
        const x = c.getBoundingClientRect();
        return x.width && x.left < b.right && x.right > b.left && x.top < b.bottom && x.bottom > b.top;
      }).map((c) => c.id || c.className.split(' ')[0]);
      const d = dock.getBoundingClientRect();
      const onDock = b.left < d.right && b.right > d.left && b.top < d.bottom && b.bottom > d.top;
      const under = [];
      for (const [px, py] of [[b.left + 10, d.bottom - 10], [b.left + 32, d.bottom - 30], [b.right - 10, d.bottom - 50]]) {
        const e = document.elementsFromPoint(px, py).find((x) => !buddy.contains(x));
        under.push(e ? (e.id || e.className.toString().split(' ')[0] || e.tagName) + box(e) : null);
      }
      return { under, buddy: box(buddy), dock: box(dock), onDock, perch: window.nmb?.perch, covered };
    });
    console.log(W, i, JSON.stringify(r));
    }
    await browser.close();
  }
})();
