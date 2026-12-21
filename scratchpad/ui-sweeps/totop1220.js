// Owner bug 2026-12-20: the document editor's back-to-top button (a) stayed put over the open Suggestions panel's
// header and (b) drew in front of the document kebab menu, over its "View" item. Measured by rect and elementFromPoint.
//   BASE=http://127.0.0.1:8797 SIZE=1440x900 THEME=dark node scratchpad/ui-sweeps/totop1220.js   (exit 1 on a failure)
const { boot } = require('./lib.js');
const { openDoc } = require('./docopen.js');
const [W, H] = (process.env.SIZE || '1440x900').split('x').map(Number);
const out = [];
const check = (name, ok, detail) => out.push({ name, ok: !!ok, detail });
const rect = (sel) => `(() => { const e = document.querySelector(${JSON.stringify(sel)}); if (!e) return null; const r = e.getBoundingClientRect(); return {l: +r.left.toFixed(1), t: +r.top.toFixed(1), r: +r.right.toFixed(1), b: +r.bottom.toFixed(1)}; })()`;
const hits = (a, b) => a && b && a.l < b.r && a.r > b.l && a.t < b.b && a.b > b.t;
(async () => {
  const { browser, page } = await boot({ viewport: { width: W, height: H } });
  await openDoc(page, { title: 'Totop sweep', content: '# Long\n\n' + ('This is is a very very long line of words that go on. '.repeat(6) + '\n\n').repeat(60) });
  await page.evaluate(() => document.querySelector('#doc-editor .cm-scroller').scrollTo({ top: 600 }));
  await page.waitForTimeout(600);
  const z = await page.evaluate(() => getComputedStyle(document.getElementById('scroll-top')).zIndex);
  const vis = await page.evaluate(() => document.getElementById('scroll-top').classList.contains('visible'));
  // At 390 the document scrolls in a phone layout this sweep does not drive: a button that never shows is noted, not scored.
  if (!vis && W < 600) { console.log('390: button not offered after the scroll (phone document layout), nothing to score'); await browser.close(); return; }
  check('button visible after scroll', vis, { z });
  // Suggestions panel
  await page.evaluate(() => document.getElementById('doc-prose').click());
  await page.waitForTimeout(800);
  const btn = await page.evaluate(rect('#scroll-top'));
  const panel = await page.evaluate(rect('#doc-prose-panel:not(.hidden)'));
  const ed = await page.evaluate(rect('#doc-editor .cm-scroller'));
  check('suggestions panel open', !!panel, panel);
  check('button not over the Suggestions panel', panel && !hits(btn, panel), { btn, panel });
  check('button inside the editor scroll area', ed && btn.l >= ed.l && btn.r <= ed.r && btn.b <= ed.b && btn.t >= ed.t, { btn, ed });
  await page.evaluate(() => document.getElementById('doc-prose').click());
  await page.waitForTimeout(500);
  // Kebab menu
  if (process.env.BEFORE_Z) await page.evaluate((z) => { document.getElementById('scroll-top').style.zIndex = z; }, process.env.BEFORE_Z); // the old layer (32), to measure the change
  await page.evaluate(() => document.querySelector('#doc-dock-menu > summary').click());
  await page.waitForTimeout(500);
  // The row under the button's own box (the owner's "View" item sat there): the centre of the overlap of the open list and the button.
  const view = await page.evaluate(() => {
    const l = document.querySelector('#doc-dock-menu .doc-dock-menu-list');
    const m = l.getBoundingClientRect(), b = document.getElementById('scroll-top').getBoundingClientRect();
    const x = (Math.max(m.left, b.left) + Math.min(m.right, b.right)) / 2, y = (Math.max(m.top, b.top) + Math.min(m.bottom, b.bottom)) / 2;
    const overlap = Math.min(m.right, b.right) > Math.max(m.left, b.left) && Math.min(m.bottom, b.bottom) > Math.max(m.top, b.top);
    const top = overlap && document.elementFromPoint(x, y);
    return { overlap, x, y, top: top && (top.id || top.className || top.tagName), menu: !!(top && top.closest('#doc-dock-menu')) };
  });
  const btn2 = await page.evaluate(rect('#scroll-top'));
  check('kebab menu open', await page.evaluate(() => document.getElementById('doc-dock-menu').open), view);
  check('menu item is on top where the button and the menu overlap (or they do not overlap)', !view.overlap || view.menu, view);
  const lay = await page.evaluate(() => ({ btn: getComputedStyle(document.getElementById('scroll-top')).zIndex, btnPos: getComputedStyle(document.getElementById('scroll-top')).position }));
  console.log(JSON.stringify({ size: `${W}x${H}`, theme: process.env.THEME || 'light', btn, btn2, lay }));
  for (const c of out) console.log((c.ok ? 'ok   ' : 'FAIL ') + c.name + ' ' + JSON.stringify(c.detail));
  await browser.close();
  process.exit(out.some((c) => !c.ok) ? 1 : 0);
})();
