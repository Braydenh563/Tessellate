// The measure behind tests/test_textsize_undo_1226.py: a look kept on this device alone, changed in one press, says so with
// an Undo that puts it back. Prints one JSON object. Env: BASE, SWEEPS, THEME, W.
const { boot } = require(process.env.SWEEPS + '/lib.js');
(async () => {
  const width = Number(process.env.W || 1440);
  const phone = width < 600;
  const { browser, page } = await boot({ viewport: { width, height: phone ? 844 : 900 }, hasTouch: phone, isMobile: phone });
  const press = async (locator) => (phone ? locator.tap() : (await locator.focus(), page.keyboard.press('Enter')));
  const size = () => page.evaluate(() => [localStorage.getItem('fontsize'), parseFloat(getComputedStyle(document.documentElement).fontSize)]);
  const out = {};
  await page.evaluate(() => openSettingsModal('appearance'));
  await page.evaluate(() => document.querySelectorAll('#settings-appearance details').forEach((fold) => (fold.open = true)));
  for (const [name, control, said] of [
    ['text', '#fontsize-seg button[data-fontsize="large"]', /^Text size/],
    ['zoom', '#zoom-in', /^Zoom/],
  ]) {
    await page.locator(control).waitFor({ state: 'visible', timeout: 30000 });
    await page.evaluate(() => document.querySelectorAll('.toast').forEach((toast) => toast.remove()));
    const before = await size();
    await press(page.locator(control));
    const toast = page.locator('.toast').filter({ hasText: said });
    await toast.waitFor({ timeout: 15000 });
    const changed = await size();
    await press(toast.getByRole('button', { name: 'Undo' }));
    await page.waitForTimeout(800);
    out[name] = { said: (await toast.count()) ? await toast.first().textContent() : '', before, changed, after: await size(),
      zoom: await page.evaluate(() => localStorage.getItem('zoom')) };
  }
  console.log(JSON.stringify(out));
  await browser.close();
})();
