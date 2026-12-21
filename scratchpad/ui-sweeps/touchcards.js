// Phone touch targets L-ui-modernisation-2133: note card meta chips, card More actions, dashboard digest links, at 390 on a touch context.
const { boot } = require('./lib.js');
(async () => {
  const { browser, page } = await boot({ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true });
  const measure = async (label, sel) => {
    const r = await page.evaluate((sel) => [...document.querySelectorAll(sel)].filter((e) => e.getClientRects().length).slice(0, 40).map((e) => { const b = e.getBoundingClientRect(); return [Math.round(b.width), Math.round(b.height)]; }), sel);
    const bad = r.filter(([w, h]) => w < 44 || h < 44);
    console.log(label, sel, 'n=' + r.length, 'under44=' + bad.length, JSON.stringify(r.slice(0, 3)));
    return bad.length;
  };
  let fails = 0;
  await page.evaluate(() => window.showTab?.('notes') || document.querySelector('[data-tab="notes"]')?.click());
  await page.waitForTimeout(1500);
  // Chips and More actions paint 24 and 32px tall; their target is a transparent overhang (::after, 01-forms-settings.css), so the hit is read with elementFromPoint 21px above and below the centre.
  const hit = await page.evaluate(() => [...document.querySelectorAll('#entry-list .chip-interactive, #entry-list .menu-wrap > button')].filter((e) => e.getClientRects().length).filter((e) => { const r = e.getBoundingClientRect(); if (!(r.top > 30 && r.bottom < innerHeight - 30)) return false; const c = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2); return !!c && (c === e || e.contains(c)); /* a control under the floating New note button is scrolled behind it, not short of target */ }).map((e) => { const b = e.getBoundingClientRect(); const x = b.x + b.width / 2, y = b.y + b.height / 2; const ok = [-21, 21].map((dy) => { const t = document.elementFromPoint(x, y + dy); return !!t && (t === e || e.contains(t)); }); return ok.every(Boolean) ? true : e.className + ' ' + JSON.stringify(ok) + ' over=' + [-21,21,0].map((dy) => { const t = document.elementFromPoint(x, y + dy); return t && (t.id || t.className || t.tagName); }) + ' y=' + Math.round(b.y); }));
  console.log('notes chips and More: n=' + hit.length, 'hit44 failures=' + hit.filter((h) => h !== true).length, hit.filter((h) => h !== true));
  fails += hit.filter((h) => h !== true).length;
  await page.evaluate(() => window.showTab?.('dashboard') || document.querySelector('[data-tab="dashboard"]')?.click());
  await page.waitForTimeout(1500);
  fails += await measure('dash', '[role="link"]');
  fails += await measure('dash', '.digest-day-open');
  console.log(fails ? 'FAIL ' + fails : 'PASS');
  await browser.close();
  process.exit(fails ? 1 : 0);
})();
