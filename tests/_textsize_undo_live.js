// The measure behind tests/test_textsize_undo_1226.py: a look kept on this device alone, changed in one press, says so with
// an Undo that puts it back. Prints one JSON object. Env: BASE, SWEEPS, THEME, W.
const { boot } = require(process.env.SWEEPS + '/lib.js');
(async () => {
  const width = Number(process.env.W || 1440);
  const phone = width < 600;
  const { browser, page } = await boot({ viewport: { width, height: phone ? 844 : 900 }, hasTouch: phone, isMobile: phone });
  const press = async (locator) => {
    if (phone) return locator.tap();
    await locator.focus();
    return page.keyboard.press((await locator.getAttribute('type')) === 'checkbox' ? 'Space' : 'Enter');
  };
  const out = {};
  await page.evaluate(() => openSettingsModal('appearance'));
  await page.evaluate(() => document.querySelectorAll('#settings-appearance details').forEach((fold) => (fold.open = true)));
  const state = () => page.evaluate(() => {
    const root = document.documentElement;
    const look = Object.fromEntries(['fontsize', 'zoom', 'border-style', 'contrast', 'perf', 'motion', 'bg-motion'].map((key) => [key, localStorage.getItem(key)]));
    return { ...look, px: parseFloat(getComputedStyle(root).fontSize), highContrast: root.dataset.contrast === 'on' };
  });
  for (const [name, control, said, choose] of [
    ['text', '#fontsize-seg button[data-fontsize="large"]', /^Text size/],
    ['zoom', '#zoom-in', /^Zoom/],
    ['border', '#border-style-seg button[data-border-choice="dashed"]', /^Border style/],
    ['contrast', '#contrast-toggle', /^High-contrast mode/],
    ['perf', '#perf-mode', /^Performance mode/, 'on'],
    //: One press that moves two keys: Off also stills the background art, and one Undo puts both back.
    ['motion', '#motion-seg button[data-motion-choice="off"]', /^Motion/],
  ]) {
    await page.locator(control).waitFor({ state: 'visible', timeout: 30000 });
    await page.evaluate(() => document.querySelectorAll('.toast').forEach((toast) => toast.remove()));
    const before = await state();
    if (choose) await page.locator(control).selectOption(choose);
    else await press(page.locator(control));
    const toast = page.locator('.toast').filter({ hasText: said });
    await toast.waitFor({ timeout: 15000 });
    const changed = await state();
    const words = await toast.first().textContent();
    await press(toast.first().getByRole('button', { name: 'Undo' }));
    await page.waitForTimeout(1500);
    out[name] = { words, before, changed, after: await state() };
  }
  console.log(JSON.stringify(out));
  await browser.close();
})();
