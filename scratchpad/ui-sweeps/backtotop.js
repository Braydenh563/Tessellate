// Back-to-top on every tab: wheel the tab's real scroller down, press #scroll-top, measure
// the scroller's scrollTop before and after, and elementFromPoint at the button's centre.
//   BASE=http://127.0.0.1:8781 W=1440 H=900 node scratchpad/ui-sweeps/backtotop.js
const { boot } = require('./lib.js');
const W = +(process.env.W || 1440), H = +(process.env.H || 900);
(async () => {
  const phone = W < 600;
  const { browser, page } = await boot({ viewport: { width: W, height: H }, ...(phone ? { hasTouch: true, isMobile: true } : {}) });
  await page.evaluate(async () => {
    if ((await (await fetch('/api/entries?limit=1')).json()).length === 0 || true) {
      const words = 'alpha beta gamma delta epsilon zeta eta theta iota kappa lambda mu'.split(' ');
      for (let i = 0; i < 80; i++) await apiJson('/entries', { method: 'POST', body: JSON.stringify({ content: `# Note ${i}\n\n` + words.join(' ') + `\n- [ ] todo ${i}`, defer_filing: true }) });
    }
  });
  const tabs = ['dashboard', 'notes', 'library', 'timeline', 'reminders', 'settings'];
  const rows = [];
  for (const tab of tabs) {
    await page.evaluate((t) => switchTab(t), tab);
    await page.waitForTimeout(1500);
    const info = await page.evaluate(() => {
      const t = scrollTopTargetEl();
      window.__t = t;
      return { target: t ? (t.id || t.className) : null, sh: t && t.scrollHeight, ch: t && t.clientHeight };
    });
    await page.mouse.move(W / 2, H / 2);
    for (let i = 0; i < 40; i++) { await page.mouse.wheel(0, 300); await page.waitForTimeout(25); }
    // Touch contexts ignore the wheel: scroll the real scroller directly.
    await page.evaluate(() => { const t = window.__t; if (t && t.scrollHeight > t.clientHeight + 800 && t.scrollTop < 500) t.scrollTop = 3000; });
    await page.waitForTimeout(700);
    const before = await page.evaluate(() => ({ top: window.__t && window.__t.scrollTop, vis: document.getElementById('scroll-top').classList.contains('visible') }));
    let hit = null, after = null;
    if (before.vis) {
      hit = await page.evaluate(() => { const b = document.getElementById('scroll-top'); const r = b.getBoundingClientRect(); const e = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); return e === b || b.contains(e) ? 'button' : (e && (e.id || e.className)); });
      await page.click('#scroll-top', { timeout: 3000 }).catch((e) => { hit = 'clickfail ' + String(e).slice(0, 60); });
      await page.waitForTimeout(3000);
      after = await page.evaluate(() => window.__t.scrollTop);
    }
    rows.push({ tab, ...info, before: before.top, visible: before.vis, hit, after });
  }
  console.table(rows);
  const bad = rows.filter((r) => r.sh > r.ch + 800 && (!r.visible || r.hit !== 'button' || r.after > 5));
  console.log(bad.length ? 'FAIL ' + JSON.stringify(bad.map((r) => r.tab)) : 'PASS');
  await browser.close();
  process.exit(bad.length ? 1 : 0);
})();
