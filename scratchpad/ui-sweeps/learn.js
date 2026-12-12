// 12z learnability (UI_MODERNISATION, INBOX 749): the plan's five measures.
//
//   1. First paint to a saved note on a FRESH data dir, no help opened: unlock
//      (setup), dismiss the welcome with Escape, the Notes tab's "Add a note"
//      line, type, Save, the note in the list. Prints seconds and actions.
//   2. Tour steps: `toursteps.js` (every step at 1440 and 390); run it apart.
//   3. Help per surface: on each tab, visible icon-only controls (no visible
//      words) with neither a tooltip (`title`), nor `aria-describedby`, nor a
//      `data-help-for` popover. Bar: 0.
//   4. Guide answers for twenty first-week tasks: tests/test_learnability_12z.py.
//   5. Shortcuts: every entry of the `shortcuts` registry is a row of the ?
//      sheet (#shortcut-list). Bar: all.
//
//   bash scratchpad/ui-sweeps/serve.sh 8783 <new empty dir>   (fresh, for 1)
//   BASE=http://127.0.0.1:8783 node learn.js
// Not lib.js's boot for 1: that marks the welcome done before the app loads.
const { chromium } = require('/opt/node22/lib/node_modules/playwright');
const BASE = process.env.BASE || 'http://127.0.0.1:8783';
const PW = 'testpassword123';

(async () => {
  const browser = await chromium.launch();
  const page = await (await browser.newContext({ viewport: { width: 1440, height: 900 } })).newPage();
  let actions = 0;
  const t0 = Date.now();
  await page.goto(BASE, { waitUntil: 'domcontentloaded' });
  await page.fill('#lock-password', PW); actions++;
  const confirm = page.locator('#lock-confirm');
  if (await confirm.count() && await confirm.isVisible()) { await confirm.fill(PW); actions++; }
  await page.click('#lock-submit'); actions++;
  await page.waitForSelector('#tab-bar', { state: 'visible', timeout: 30000 });
  // The welcome (first run) asks first; a person with no help closes it.
  await page.waitForTimeout(1500);
  for (let i = 0; i < 3; i++) {
    const open = await page.evaluate(() => [...document.querySelectorAll('.modal-overlay, #onboarding-overlay, #tour-card')].some((e) => !e.classList.contains('hidden') && e.getBoundingClientRect().height > 0));
    if (!open) break;
    await page.keyboard.press('Escape'); actions++;
    await page.waitForTimeout(400);
  }
  await page.click('#tab-btn-notes').catch(() => {}); actions++;
  await page.click('#capture-bar-input'); actions++;
  await page.waitForTimeout(800);
  if (process.env.SHOT) await page.screenshot({ path: process.env.SHOT });
  // The line opens the note card over the list; its body is the visible
  // textarea, its button Save.
  await page.locator('textarea:visible').last().click(); actions++;
  await page.keyboard.type('My first note, about the garden.'); actions++;
  await page.getByRole('button', { name: 'Save', exact: true }).filter({ visible: true }).first().click(); actions++;
  await page.waitForFunction(() => /garden/.test(document.querySelector('#entry-list')?.innerText || ''), null, { timeout: 30000 });
  console.log(`1 first paint to a saved note: ${((Date.now() - t0) / 1000).toFixed(1)} s, ${actions} actions (bar: under 60 s)`);

  // 3: icon-only controls with nothing that explains them, per tab.
  const tabs = await page.evaluate(() => [...document.querySelectorAll('#tab-bar [role="tab"]')].map((b) => b.id));
  for (const id of tabs) {
    await page.evaluate((i) => document.getElementById(i).click(), id);
    await page.waitForTimeout(900);
    const r = await page.evaluate(() => {
      const vis = (el) => { const b = el.getBoundingClientRect(); return b.width >= 4 && b.height >= 4 && el.checkVisibility() && b.bottom > 0 && b.top < innerHeight; };
      const helped = new Set([...document.querySelectorAll('[data-help-for]')].map((e) => e.getAttribute('data-help-for')));
      const ctrls = [...document.querySelectorAll('button, [role="button"], select, input:not([type="hidden"])')].filter(vis);
      const bare = ctrls.filter((c) => {
        const words = (c.innerText || '').trim();
        if (words.length > 1 || c.matches('input, select')) return false;
        return !c.title && !c.getAttribute('aria-describedby') && !(c.id && helped.has(c.id));
      });
      return { visible: ctrls.length, bare: bare.length, which: bare.slice(0, 6).map((c) => c.id || c.getAttribute('aria-label') || c.className) };
    });
    console.log(`3 ${id}: ${r.visible} visible controls, ${r.bare} icon-only with no tooltip or help ${JSON.stringify(r.which)}`);
  }

  // 5: the shortcut registry against the ? sheet.
  const s = await page.evaluate(async () => {
    const ids = Object.keys(typeof shortcuts === 'object' ? shortcuts : {});
    document.dispatchEvent(new KeyboardEvent('keydown', { key: '?', shiftKey: true, bubbles: true }));
    await new Promise((ok) => setTimeout(ok, 800));
    const sheet = document.getElementById('shortcut-list');
    const text = (sheet?.innerText || '').toLowerCase();
    const rows = sheet ? sheet.querySelectorAll('[data-id], li, tr').length : 0;
    const missing = ids.filter((i) => !(sheet && sheet.querySelector(`[data-id="${i}"], [data-shortcut-id="${i}"]`)) && !text.includes((shortcuts[i].label || i).toLowerCase()));
    return { registry: ids.length, rows, missing };
  });
  console.log(`5 shortcuts: ${s.registry} in the registry, ${s.registry - s.missing.length} on the ? sheet ${JSON.stringify(s.missing)} (bar: all)`);
  await browser.close();
})();
