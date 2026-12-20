// L-chat-727: the capture bar's attach button opens the file picker on the first click, and the files
// picked are staged on the card. Before the fix no filechooser event fired within 4 s (the click's user
// activation was spent on two lazy loads). Prints FAIL lines; none means it holds.
const { boot } = require('./lib.js');
const fs = require('fs');
const os = require('os');
const path = require('path');
(async () => {
  const { browser, page } = await boot({});
  await page.evaluate(() => switchTab('notes'));
  await page.waitForTimeout(800);
  const button = page.locator('#capture-bar-picture');
  const label = await button.getAttribute('aria-label');
  const icon = await button.locator('i').getAttribute('class');
  const started = Date.now();
  const chooser = await Promise.all([page.waitForEvent('filechooser', { timeout: 4000 }), button.click()]).then(([c]) => c, () => null);
  console.log(JSON.stringify({ label, icon, chooser: Boolean(chooser), ms: Date.now() - started, multiple: chooser?.isMultiple() }));
  if (!chooser) console.log('FAIL the first click opened no file picker');
  if (chooser) {
    const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'attach727-'));
    const files = ['notes.txt', 'table.csv', 'paper.pdf'].map((name) => { const f = path.join(dir, name); fs.writeFileSync(f, 'attach727'); return f; });
    await chooser.setFiles(files);
    await page.waitForTimeout(1500);
    const staged = await page.evaluate(() => ({
      open: !document.querySelector('.capture-card')?.hidden,
      chips: [...document.querySelectorAll('.capture-card-chips .att-chip, .capture-card-chips > *')].map((c) => c.textContent.trim().slice(0, 30)),
      accept: document.querySelector('.capture-bar-file')?.accept.split(',').length,
    }));
    console.log(JSON.stringify(staged));
    if (!staged.open) console.log('FAIL the card is not open after picking');
    for (const name of ['notes.txt', 'table.csv', 'paper.pdf']) if (!staged.chips.some((c) => c.includes(name))) console.log(`FAIL ${name} was not staged`);
  }
  await browser.close();
})();
