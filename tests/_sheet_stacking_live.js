// The measure behind tests/test_sheet_stacking.py. Prints one JSON object.
// 1) A theme toast raised while Settings is open is the topmost thing at its own centre (L-ui-modernisation-385).
// 2) With the Notes sidebar collapsed and peeked under a real pointer, Settings and the palette are topmost over the
//    rail and the peek's body, and the peek itself is topmost with no sheet open (L-ui-modernisation-386).
// Env: BASE, SWEEPS, W.
const { boot } = require(process.env.SWEEPS + '/lib.js');
const W = Number(process.env.W || 1440);
(async () => {
  const { browser, page } = await boot({ viewport: { width: W, height: 900 }, serviceWorkers: 'block' });
  await page.waitForTimeout(1200);
  const top = (sel) => page.evaluate((s) => {
    const el = document.querySelector(s); if (!el) return null;
    const b = el.getBoundingClientRect(); const hit = document.elementFromPoint(b.x + b.width / 2, b.y + b.height / 2);
    return !!hit && (hit === el || el.contains(hit));
  }, sel);
  const out = {};
  await page.evaluate(() => switchTab('notes')); await page.waitForTimeout(800);
  await page.evaluate(() => openSettingsModal('appearance')); await page.waitForTimeout(900);
  await page.evaluate(() => { document.querySelectorAll('#toast-box .toast').forEach((t) => t.remove()); document.getElementById('theme-surprise').click(); });
  await page.waitForTimeout(600);
  await page.evaluate(() => { document.querySelector('#toast-box .toast').id = 'probe-toast'; });
  out.toastOverSettings = await top('#probe-toast');
  await page.evaluate(() => closeSettingsModal()); await page.waitForTimeout(400);
  await page.evaluate(() => document.getElementById('sidebar').querySelector('.sidebar-collapse-toggle').click()); await page.waitForTimeout(500);
  const rail = await page.evaluate(() => { const b = document.getElementById('sidebar').getBoundingClientRect(); return [b.x + b.width / 2, b.y + b.height / 2]; });
  const cover = () => page.evaluate(() => {
    const b = document.getElementById('sidebar').getBoundingClientRect();
    return [[b.x + b.width / 2, b.y + b.height / 2], [b.x + b.width / 2, b.y + 40]].map(([x, y]) => { const e = document.elementFromPoint(x, y); return e ? (e.closest('#sidebar') ? 'peek' : (e.closest('#settings-modal, #palette-overlay')?.id || 'other')) : 'none'; });
  });
  await page.mouse.move(rail[0], rail[1]); await page.waitForFunction(() => document.getElementById('sidebar').getBoundingClientRect().width > 48); await page.waitForTimeout(500);
  out.peekAlone = await cover();
  out.peekWidth = await page.evaluate(() => document.getElementById('sidebar').getBoundingClientRect().width);
  await page.evaluate(() => openSettingsModal('appearance')); await page.waitForTimeout(700);
  out.overSettings = await cover();
  await page.evaluate(() => closeSettingsModal()); await page.waitForTimeout(300);
  await page.mouse.move(rail[0], rail[1]); await page.waitForTimeout(700);
  await page.evaluate(() => document.dispatchEvent(new KeyboardEvent('keydown', { key: 'k', ctrlKey: true, bubbles: true }))); await page.waitForTimeout(600);
  out.overPalette = await cover();
  console.log(JSON.stringify(out)); await browser.close();
})();
