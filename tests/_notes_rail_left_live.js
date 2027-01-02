// Notes left for Ask while the column's code is still on its way: nothing of the column stays (L-general-12852).
const { boot } = require(process.env.SWEEPS + '/lib.js');
(async () => {
  const { browser, page } = await boot({ viewport: { width: 1440, height: 900 } });
  await page.evaluate(() => apiJson('/entries', { method: 'POST', body: JSON.stringify({ content: 'The boat is in the shed' }) }));
  //: A window whose files come over the network, not from the service worker, so the column's code can be held back.
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 }, serviceWorkers: 'block', storageState: await page.context().storageState() });
  const late = await context.newPage();
  let release;
  const held = new Promise((go) => { release = go; });
  let asked = 0;
  await late.route(/page-aside\.js|notes-rail-spy\.js/, async (route) => { asked += 1; await held; await route.continue(); });
  await late.goto(page.url(), { waitUntil: 'domcontentloaded' });
  await late.waitForFunction(() => typeof switchTab === 'function' && document.querySelectorAll('#entry-list > li[data-id]').length);
  await late.evaluate(() => switchTab('notes'));
  await late.waitForFunction(() => document.getElementById('notes-rail-body').getAttribute('aria-busy') === 'true');
  await late.evaluate(() => showNotesSection('ask'));
  await late.waitForTimeout(300);
  release();
  await late.waitForSelector('.notes-rail-resize', { state: 'attached' });
  await late.waitForTimeout(1000);
  const seen = () => late.evaluate(() => {
    const shown = (e) => e.getClientRects().length > 0;
    const main = document.querySelector('#tab-notes .tab-main').getBoundingClientRect();
    return {
      grip: shown(document.querySelector('.notes-rail-resize')),
      column: shown(document.getElementById('notes-rail')),
      spare: Math.round(document.documentElement.clientWidth - main.right),
    };
  });
  const ask = await seen();
  await late.evaluate(() => showNotesSection('browse'));
  await late.waitForTimeout(1500);
  console.log(JSON.stringify({ asked, ask, browse: await seen() }));
  await browser.close();
})().catch((error) => { console.error(error); process.exit(1); });
