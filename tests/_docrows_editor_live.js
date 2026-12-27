// The measure behind tests/test_docrows_editor_1226.py: right-to-left lines in the editors, and Ctrl+F from a menu over
// a note's edit box. Prints one JSON object. Env: BASE (the server), SWEEPS (scratchpad/ui-sweeps).
const { boot } = require(process.env.SWEEPS + '/lib.js');
(async () => {
  const { browser, page } = await boot({ viewport: { width: 1440, height: 900 } });
  const out = {};
  const ids = await page.evaluate(async () => {
    const post = (path, body) => apiJson(path, { method: 'POST', body: JSON.stringify(body) }).then((made) => made.id);
    return {
      doc: await post('/documents', { title: 'rtl', file_type: 'md', content: 'plain line\n\n- פריט ראשון\n\n> ציטוט\n' }),
      note: await post('/entries', { content: 'A note about alot of thingss here.\n\nשלום עולם.' }),
    };
  });
  const lines = () => [...document.querySelectorAll('.cm-content')].filter((box) => box.getClientRects().length).at(-1).querySelectorAll('.cm-line');
  await page.evaluate(async (id) => { switchTab('documents'); await new Promise((r) => setTimeout(r, 400)); await loadDocuments(id); setDocView('live'); }, ids.doc);
  await page.waitForFunction(() => document.querySelector('.cm-md-quote'), null, { timeout: 30000 });
  out.doc = await page.evaluate((pick) => [...eval(pick)()].map((line) => {
    const style = getComputedStyle(line);
    return { text: line.textContent.trim(), direction: style.direction, bar: style.borderRightWidth, hang: style.paddingRight };
  }), `(${lines})`);
  await page.evaluate(async (id) => { switchTab('notes'); appState.set('note', id); await loadEntries(); }, ids.note);
  await page.click('#entry-edit-content');
  await page.waitForSelector('.note-surface [data-note-grammar]', { timeout: 60000 });
  out.note = await page.evaluate((pick) => [...eval(pick)()].map((line) => getComputedStyle(line).direction), `(${lines})`);
  await page.locator('.note-surface [data-note-grammar]').first().click();
  await page.waitForFunction(() => document.activeElement?.closest('.action-menu'), null, { timeout: 10000 });
  await page.keyboard.press('Control+f');
  await page.waitForTimeout(500);
  out.find = await page.evaluate(() => ({
    note: !!document.querySelector('.note-surface .cm-search'), field: document.activeElement.getAttribute('name'),
    page: !!document.querySelector('#global-find-bar:not(.hidden)'),
  }));
  console.log(JSON.stringify(out));
  await browser.close();
})();
