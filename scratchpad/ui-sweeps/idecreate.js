// L-documents-1101: the code IDE after a create and after a type switch, driven through the DOM only (no docTypeChoose).
// New code file (the Library's own opener, then the template dialog's button) and md -> Python through the foot's type menu:
// the editor is 1120 px wide in the code class, and Ctrl+J opens exactly one run panel.
//   BASE=http://127.0.0.1:8791 node scratchpad/ui-sweeps/idecreate.js
const { boot } = require('./lib.js');
let bad = 0;
const want = (name, ok, got) => { if (!ok) bad++; console.log(ok ? 'ok  ' : 'FAIL', name, JSON.stringify(got)); };
async function create() {
  const { browser, page } = await boot({ viewport: { width: 1440, height: 900 } });
  await page.evaluate(async () => { await ensureModule('library'); await LIBRARY_CREATE_BY_KIND.code.run(); });
  await page.waitForSelector('#doc-template-list .doc-template-group', { timeout: 10000 });
  const picked = await page.evaluate(() => { const r = document.querySelector('#doc-template-list [aria-checked="true"], #doc-template-list .doc-template-choice[aria-checked=true]'); const u = document.getElementById('doc-template-use'); u.click(); return r ? r.textContent.trim().slice(0, 30) : 'none checked'; });
  await page.waitForSelector('#doc-editor .cm-content', { state: 'visible', timeout: 15000 });
  await page.waitForTimeout(1500);
  const m = async () => page.evaluate(() => {
    const ed = document.querySelector('#doc-editor .cm-editor');
    const ln = document.querySelector('#doc-editor .cm-line');
    return { cmW: Math.round(ed.getBoundingClientRect().width), codeClass: document.getElementById('doc-editor').classList.contains('doc-content-code') || !!document.querySelector('.doc-content-code'), font: ln && getComputedStyle(ln).fontFamily.slice(0, 30), panels: document.querySelectorAll('.cm-run-panel').length, large: !!document.querySelector('.dialog-large:not([hidden])') };
  });
  const first = await m(); want('created: cm 1120, code class, no panel yet', first.cmW === 1120 && first.codeClass && first.panels === 0, first);
  await page.click('#doc-editor .cm-content'); await page.keyboard.press('Control+j'); await page.waitForTimeout(700);
  const one = await m(); want('Ctrl+J: one run panel', one.panels === 1, one);
  await page.keyboard.press('Control+j'); await page.keyboard.press('Control+j'); await page.waitForTimeout(500);
  const again = await m(); want('two more presses: still one', again.panels === 1, again);
  await browser.close();
}
async function switchType() {
  const { browser, page } = await boot({ viewport: { width: 1440, height: 900 } });
  await page.evaluate(async () => { switchTab('documents'); const r = await api('/documents', { method: 'POST', body: JSON.stringify({ title: 'Plain doc', content: '# hi\n\ntext\n' }) }); const d = await r.json(); await openDocument(d.id); });
  await page.waitForSelector('#doc-editor .cm-content', { state: 'visible', timeout: 15000 });
  await page.waitForTimeout(1000);
  const m = () => page.evaluate(() => { const ed = document.querySelector('#doc-editor .cm-editor'); return { cmW: Math.round(ed.getBoundingClientRect().width), code: !!document.querySelector('.doc-content-code'), panels: document.querySelectorAll('.cm-run-panel').length }; });
  want('md is 736 wide', (await m()).cmW === 736, await m());
  await page.evaluate(() => document.getElementById('doc-type-button').click());
  await page.waitForTimeout(400);
  const row = await page.evaluate(() => { const r = [...document.querySelectorAll('[role=menuitem], [role=menuitemradio], .kebab-menu button')].find((b) => /Python/.test(b.textContent)); if (!r) return 'no row'; r.click(); return r.textContent.trim().slice(0, 30); });
  await page.waitForTimeout(1500);
  const sw = await m(); want('Python: cm 1120, code class', sw.cmW === 1120 && sw.code && sw.panels === 0, sw);
  await page.click('#doc-editor .cm-content'); await page.keyboard.press('Control+j'); await page.waitForTimeout(700);
  const j = await m(); want('Ctrl+J: one run panel', j.panels === 1, j);
  await browser.close();
}
(async () => { await create(); await switchType(); process.exit(bad ? 1 : 0); })();
