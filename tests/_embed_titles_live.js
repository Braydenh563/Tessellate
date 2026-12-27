// The measure behind tests/test_embed_titles_1226.py: what the note list and the timeline call a note that is only an embed.
// Prints one JSON object. Env: BASE (the server), SWEEPS (scratchpad/ui-sweeps).
const { boot } = require(process.env.SWEEPS + '/lib.js');
(async () => {
  const { browser, page } = await boot({ viewport: { width: 1440, height: 900 } });
  const ids = await page.evaluate(async () => {
    const post = (content) => apiJson('/entries', { method: 'POST', body: JSON.stringify({ content }) }).then((made) => made.id);
    return [await post('![[Allotment]]'), await post('![[board:1|House jobs]]'), await post('![[Allotment#^ab12]]')];
  });
  await page.evaluate(async () => { switchTab('notes'); await loadEntries(); });
  await page.waitForSelector(`li[data-id="${ids[0]}"][aria-label]`, { timeout: 30000 });
  const list = await page.evaluate((all) => all.map((id) => document.querySelector(`li[data-id="${id}"]`)?.getAttribute('aria-label')), ids);
  await page.evaluate(() => switchTab('timeline'));
  await page.waitForSelector('.timeline-row-title, .timeline-col-title', { timeout: 30000 });
  await page.waitForTimeout(500);
  const timeline = await page.evaluate(() => [...new Set([...document.querySelectorAll('.timeline-row-title, .timeline-col-title')]
    .map((node) => node.textContent.trim()).filter((text) => /Allot|House/.test(text)))].sort());
  console.log(JSON.stringify({ list, timeline }));
  await browser.close();
})();
