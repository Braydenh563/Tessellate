// L-general-76: a spot kept on Notes (a perch on a panel) must be where the companion settles after a reload.
// BASE=http://127.0.0.1:8781 PLAYWRIGHT_BROWSERS_PATH=/opt/pw-browsers node scratchpad/ui-sweeps/reloadspot76.js
const { boot } = require('./lib.js');
(async () => {
  const w = Number(process.env.W || 1280), h = Number(process.env.H || 720);
  const { browser, page } = await boot({ viewport: { width: w, height: h } });
  page.on('console', (m) => { if (m.text().startsWith('DBG76')) console.log(m.text()); });
  await page.evaluate(() => { localStorage.removeItem('nm-buddy-spots'); prefs.set('avatar-buddy', 'atlas'); syncNameMarkBuddy(); });
  await page.evaluate(() => revealTab('notes'));
  await page.waitForTimeout(3500);
  const SX = Number(process.env.SX || 300), SY = Number(process.env.SY || 100);
  const kept = await page.evaluate(([process_x, process_y]) => {
    const s = nameMarkBuddyDrop(Number(process_x), Number(process_y));
    const sp = nameMarkBuddySpots(); delete sp['*']; sp.notes = nameMarkBuddySpotFor(s); nameMarkBuddyKeepSpots(sp);
    nameMarkBuddyMoveTo(document.getElementById('nm-buddy'), s, true);
    return { saved: sp.notes, at: [Math.round(s.x), Math.round(s.y)], kind: s.kind, legs: s.legs, pose: s.pose };
  }, [SX, SY]);
  console.log('kept', JSON.stringify(kept));
  await page.reload({ waitUntil: 'domcontentloaded' });
  await page.waitForTimeout(6000);
  await page.evaluate(() => {
    window.__mv = [];
    const orig = nameMarkBuddyMoveTo;
    nameMarkBuddyMoveTo = function (buddy, spot, instant) {
      window.__mv.push({ t: Math.round(performance.now()), kind: spot?.kind, x: Math.round(spot?.x), y: Math.round(spot?.y), sel: spot?.edge?.el?.id || '', stack: (new Error().stack || '').split('\n').slice(2, 5).map((l) => l.trim().replace(/\(?https?:\/\/[^ )]*\/([^/ )]+?)(\?[^:]*)?:(\d+):\d+\)?/, '$1:$3')).join(' < ') });
      return orig.call(this, buddy, spot, instant);
    };
  });
  await page.evaluate(() => revealTab('notes'));
  for (const ms of [1500, 3000, 6000]) {
    await page.waitForTimeout(ms === 1500 ? 1500 : ms === 3000 ? 1500 : 3000);
    const now = await page.evaluate(() => (typeof nmb === 'undefined' ? null : { at: [Math.round(nmb.x), Math.round(nmb.y)], kind: nmb.spot?.kind, tab: nameMarkBuddyTab() }));
    console.log(ms, JSON.stringify(now));
  }
  console.log('moves', JSON.stringify(await page.evaluate(() => window.__mv), null, 1));
  await browser.close();
})().catch((e) => { console.log('ERR ' + e.stack); process.exit(1); });
