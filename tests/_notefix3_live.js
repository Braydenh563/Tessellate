// The rows of L-general-10302 and 10303, driven in the app (tests/test_notefix3_live.py). Prints one JSON object. Env: BASE (a fresh server), SWEEPS.
const { boot } = require(process.env.SWEEPS + '/lib.js');
(async () => {
  const { browser, page } = await boot({ viewport: { width: 1440, height: 900 }, serviceWorkers: 'block' });
  const id = await page.evaluate(async () => {
    const made = await apiJson('/entries', { method: 'POST', body: JSON.stringify({ content: 'Read beside\n\nSome words to read.' }) });
    switchTab('notes'); showNotesSection('browse'); await loadEntries();
    return made.id;
  });
  const rail = () => page.evaluate(() => ({ shown: !$('notes-rail').hidden, list: $('entry-list').offsetWidth }));
  await page.locator('#notes-rail:not([hidden])').waitFor();
  const out = { before: await rail() };
  await page.evaluate((id) => openBeside('note', id), id);
  await page.locator('.beside-card').waitFor();
  await page.waitForTimeout(800);
  out.beside = await rail();
  await page.keyboard.press('Escape');
  await page.waitForTimeout(1500);
  out.after = await rail();
  //: A name over the cap is said, not cut: the dialog stays, and no category is made.
  const long = 'A very long category name that keeps going past the cap';
  await page.evaluate(() => ensureModule('categories').then(() => { window.__made = openCategoryLook(); }));
  await page.locator('input[aria-label="Category name"]').fill(long);
  await page.locator('.sheet-overlay').last().locator('button', { hasText: 'Create' }).click();
  await page.waitForTimeout(500);
  const open = () => page.locator('input[aria-label="Category name"]').count();
  out.fresh = { open: await open(), said: (await page.locator('.toast').allTextContents()).join(' ') };
  await page.keyboard.press('Escape');
  await page.keyboard.press('Escape');
  await page.evaluate(() => ensureModule('categories').then(() => { window.__asked = resolveCategoryChoice({ value: '__new__' }); }));
  await page.locator('.prompt-card input').fill(long);
  await page.locator('.prompt-card').getByRole('button', { name: 'Create' }).click();
  await page.waitForTimeout(300);
  out.asked = { open: await page.locator('.prompt-card').count(), said: await page.locator('.prompt-card').textContent() };
  out.made = await page.evaluate(async (long) => (await apiJson('/categories')).filter((c) => long.startsWith(c.name)).length, long);
  console.log(JSON.stringify(out));
  await browser.close();
})().catch((e) => { console.error(e.stack || e); process.exit(1); });
