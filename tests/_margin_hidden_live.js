// The measure behind tests/test_margin_hidden_1226.py: a note hidden with Not this, the toast gone, is listed in Settings
// and comes back beside the page. Prints one JSON object. Env: BASE, SWEEPS, THEME, W.
const { boot } = require(process.env.SWEEPS + '/lib.js');
(async () => {
  const width = Number(process.env.W || 1440);
  const phone = width < 600;
  const { browser, page } = await boot({ viewport: { width, height: phone ? 844 : 900 }, hasTouch: phone, isMobile: phone });
  const press = async (locator) => (phone ? locator.tap() : locator.click());
  const words = 'The sourdough starter needs feeding with rye flour every morning.';
  const doc = await page.evaluate(async (text) => {
    const post = (path, body) => apiJson(path, { method: 'POST', body: JSON.stringify(body) }).then((made) => made.id);
    await post('/entries', { content: `# Starter care\n\n${text}` });
    return post('/documents', { title: 'Bread week', file_type: 'md', content: text });
  }, words);
  const openDoc = async () => {
    await page.evaluate(async (id) => { switchTab('documents'); await new Promise((r) => setTimeout(r, 300)); await loadDocuments(id); setDocView('live'); }, doc);
    await page.waitForSelector('.cm-content .cm-line', { state: 'visible', timeout: 30000 });
    await page.locator('#doc-editor .cm-content .cm-line, .cm-content .cm-line').filter({ hasText: 'sourdough' }).first().click();
    await page.keyboard.press('End');
  };
  const card = () => page.locator('.doc-margin-card').filter({ hasText: 'Starter care' }).first();
  const out = {};
  await openDoc();
  await card().waitFor({ timeout: 30000 });
  await press(card().getByRole('button', { name: /^Not this/ }));
  out.gone = await page.locator('.doc-margin-card').filter({ hasText: 'Starter care' }).count();
  await page.evaluate(() => document.querySelectorAll('.toast').forEach((toast) => toast.remove()));
  await page.evaluate(() => openSettingsModal('learned'));
  const show = page.getByRole('button', { name: 'Show again: Starter care' });
  await show.waitFor({ timeout: 30000 });
  await show.scrollIntoViewIfNeeded();
  out.row = await show.evaluate((button) => {
    const row = button.closest('.setting-row');
    const box = button.getBoundingClientRect();
    return { said: row.querySelector('.setting-label').textContent, inside: box.right <= innerWidth, height: Math.round(box.height) };
  });
  if (phone) await press(show);
  else { await show.focus(); await page.keyboard.press('Enter'); }
  await page.waitForFunction(() => document.querySelector('#learned-hidden').classList.contains('hidden'), null, { timeout: 10000 });
  await page.evaluate(() => closeSettingsModal());
  await openDoc();
  await card().waitFor({ timeout: 30000 });
  out.back = await page.locator('.doc-margin-card').filter({ hasText: 'Starter care' }).count();
  console.log(JSON.stringify(out));
  await browser.close();
})();
