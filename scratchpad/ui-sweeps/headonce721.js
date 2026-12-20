// L-chat-721: a panel head holds one reset, one push and one minimise however often its panel opens, and
// the minimise sends the panel to the tray. Before the fix "Start from a template" opened four times held
// four of each. Prints FAIL lines; none means it holds. BASE=http://127.0.0.1:8790 node headonce721.js
const { boot } = require('./lib.js');
(async () => {
  const { browser, page } = await boot({});
  const count = () => page.evaluate(() => {
    const head = document.querySelector('#note-template-dialog .dialog-head');
    return Object.fromEntries(['panel-reset', 'panel-push', 'panel-min'].map((c) => [c, head.querySelectorAll('.' + c).length]));
  });
  let last = null;
  for (let i = 0; i < 4; i++) {
    await page.evaluate(() => openNoteTemplateDialog());
    await page.waitForTimeout(700);
    last = await count();
    if (i < 3) { await page.keyboard.press('Escape'); await page.waitForTimeout(400); }
  }
  console.log(JSON.stringify(last));
  for (const [name, n] of Object.entries(last)) if (n !== 1) console.log(`FAIL ${n} ${name} buttons on the head after four opens`);
  await page.click('#note-template-dialog .panel-min');
  await page.waitForTimeout(700);
  const after = await page.evaluate(() => {
    const card = document.querySelector('#note-template-dialog .dialog-head').closest('[data-panel-min]');
    return { shown: !card || getComputedStyle(card).visibility !== 'hidden', tray: document.querySelectorAll('#panel-min-tray button').length };
  });
  console.log(JSON.stringify(after));
  if (after.shown) console.log('FAIL minimise left the panel on screen');
  if (!after.tray) console.log('FAIL nothing in the tray after minimise');
  await browser.close();
})();
