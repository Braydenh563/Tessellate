// The Connections column comes back by itself when the page it made room for is closed (L-general-10302,
// tests/test_rail_returns_10302.py). Prints one JSON object. Env: BASE (a fresh server), SWEEPS.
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
  console.log(JSON.stringify(out));
  await browser.close();
})().catch((e) => { console.error(e.stack || e); process.exit(1); });
