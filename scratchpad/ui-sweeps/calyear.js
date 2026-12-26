// The calendar's year on a desktop, a touch laptop, a tablet and a phone, with the Library's picture cards and the
// Documents list on touch: one picture each, and the numbers that say they fit.
// Env: BASE, OUT (where the pictures go), THEME (dark). Args: the devices to run, all by default.
const { boot } = require('./lib.js');
const DEVICES = {
  desk: { viewport: { width: 1440, height: 900 } },
  laptop: { viewport: { width: 1366, height: 768 }, hasTouch: true },
  tablet: { viewport: { width: 820, height: 1180 }, hasTouch: true },
  phone: { viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true },
};
async function run(name) {
  const { browser, page, OUT } = await boot(DEVICES[name]);
  const errors = [];
  page.on('pageerror', (e) => errors.push(e.message));
  await page.evaluate(() => { prefs.set('timeline-view', 'calendar'); switchTab('timeline'); });
  await page.waitForTimeout(2500);
  await page.evaluate(() => timelineCal.parts.span('year'));
  await page.waitForTimeout(1500);
  await page.screenshot({ path: `${OUT}/calyear-${name}.png` });
  const year = await page.evaluate(() => {
    const pane = $('timeline-scroll');
    const from = performance.now();
    paintTimelineCalendar();
    return { paint: Math.round(performance.now() - from), over: [pane.scrollHeight - pane.clientHeight, pane.scrollWidth - pane.clientWidth], sum: document.querySelector('.timeline-cal-yearsum')?.textContent };
  });
  await page.evaluate(() => { location.hash = '#/library'; });
  await page.waitForTimeout(2000);
  await page.screenshot({ path: `${OUT}/calyear-library-${name}.png` });
  const ground = await page.evaluate(() => { const m = document.querySelector('.library-card-thumb ~ .library-card-menu'); return m && getComputedStyle(m).backgroundColor; });
  await page.evaluate(() => { location.hash = '#/docs/1'; });
  await page.waitForTimeout(2000);
  await page.screenshot({ path: `${OUT}/calyear-docs-${name}.png` });
  const menu = await page.evaluate(() => { const m = document.querySelector('.doc-item-menu'); return m && getComputedStyle(m).opacity; });
  console.log(name, JSON.stringify({ ...year, pictureMenuGround: ground, docMenuOpacity: menu, errors }));
  await browser.close();
}
(async () => { for (const name of process.argv.length > 2 ? process.argv.slice(2) : Object.keys(DEVICES)) await run(name); })();
