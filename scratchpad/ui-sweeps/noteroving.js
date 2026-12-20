// Notes list roving (L-ui-modernisation-499): Tab presses from the first card to leave the list,
// arrows card to card, Enter opens, focus survives a re-render. BASE=.. W=1440 node noteroving.js
const {boot} = require('./lib.js');
(async () => {
  const W = Number(process.env.W || 1440);
  const r = await boot({viewport: {width: W, height: W < 600 ? 800 : 900}});
  const page = r.page || r;
  await page.evaluate(() => switchTab('notes'));
  await page.waitForTimeout(1500);
  const info = await page.evaluate(() => {
    const lis = document.querySelectorAll('#entry-list > li[data-id]');
    return {n: lis.length, stops: [...document.querySelectorAll('#entries-list')].map(l => l.id)};
  });
  console.log('cards', JSON.stringify(info));
  const first = await page.evaluate(() => { const li = document.querySelector('#entry-list > li[data-id]'); li.focus(); return document.activeElement.dataset.id; });
  let n = 0, inList = true;
  while (inList && n < 700) {
    await page.keyboard.press('Tab'); n++;
    inList = await page.evaluate(() => !!document.activeElement.closest('#entry-list > li[data-id]'));
  }
  console.log('W', W, 'first', first, 'tabs to leave list', n);
  await page.evaluate(() => document.querySelector('#entry-list > li[data-id]').focus());
  const ids = [];
  for (const k of ['ArrowDown', 'ArrowDown', 'End', 'Home']) {
    await page.keyboard.press(k); await page.waitForTimeout(150);
    ids.push(await page.evaluate(() => document.activeElement.closest('#entry-list > li[data-id]')?.dataset.id + ':' + document.activeElement.tagName));
  }
  console.log('keys', ids.join(' '));
  await page.keyboard.press('ArrowDown'); await page.keyboard.press('ArrowDown');
  const cur = await page.evaluate(() => document.activeElement.closest('#entry-list > li[data-id]')?.dataset.id);
  await page.evaluate(() => { const l = document.querySelector('#entry-list'); if (typeof renderEntries==='function') renderEntries(); else if (typeof loadEntries==='function') loadEntries(); });
  await page.waitForTimeout(1500);
  const after = await page.evaluate(() => ({id: document.activeElement.closest?.('#entry-list > li[data-id]')?.dataset.id, stopId: document.querySelector('#entry-list > li[data-id][tabindex="0"]')?.dataset.id, stops: document.querySelectorAll('#entry-list > li[data-id][tabindex="0"]').length}));
  console.log('rerender focus before', cur, 'after', JSON.stringify(after));
  await page.evaluate(() => document.querySelector('#entry-list > li[data-id]').focus());
  await page.keyboard.press('ArrowDown'); await page.keyboard.press('Enter'); await page.waitForTimeout(800);
  console.log('after Enter active', await page.evaluate(() => document.activeElement.tagName + '.' + document.activeElement.className), 'editing', await page.evaluate(() => !!document.querySelector('#entry-list li textarea, #entry-list li .cm-editor')));
  await r.browser?.close();
  process.exit(0);
})().catch(e => { console.error(e); process.exit(1); });
