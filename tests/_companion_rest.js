// What a resting companion reads of an untouched page (L-general-3388), on the page's own clock run by hand.
// Prints one JSON object: for each behaviour, the reads and the looks (the reads of twelve seconds) in
// MINUTES. Env: BASE, SWEEPS (scratchpad/ui-sweeps), MINUTES.
const { boot } = require(process.env.SWEEPS + '/lib.js');
const MINUTES = Number(process.env.MINUTES);
async function rest(browserOpts, behaviour) {
  const { browser, page } = await boot({ viewport: { width: 1440, height: 900 }, serviceWorkers: 'block', buddy: 'atlas', clock: '2026-08-01T12:00:00Z', ...browserOpts });
  if (behaviour) await page.evaluate((v) => prefs.set('avatar-buddy-actions', v), behaviour);
  await page.evaluate(() => switchTab('notes'));
  await page.waitForSelector('#nm-buddy .nm-buddy-face', { state: 'attached', timeout: 15000 });
  await page.clock.runFor(30000);
  //: Its easings run on the real clock, which the run of minutes below leaves behind: let them end first.
  await new Promise((r) => setTimeout(r, 3000));
  await page.clock.runFor(5000);
  //: From here the page's time moves only by `runFor`: an installed clock also runs with the real one, so on a busy machine
  //: the three minutes counted were longer than three and held a fourth look (4 where 3 is the most, 2026-12-26).
  await page.clock.pauseAt(await page.evaluate(() => Date.now()) + 1000);
  await page.evaluate(() => {
    window.__reads = [];
    const note = () => { const at = new Error().stack || ''; if (/avatars|atlas|companion/i.test(at)) window.__reads.push([performance.now(), at.split('\n').slice(3, 14).map((l) => (l.match(/at (?:Object\.|HTML\w+\.)?([\w.]+)/) || [])[1]).join(' < ')]); };
    const wrap = (o, n) => { const f = o[n]; o[n] = function (...a) { note(); return f.apply(this, a); }; };
    for (const n of ['getBoundingClientRect', 'getClientRects', 'getAnimations', 'checkVisibility']) wrap(Element.prototype, n);
    for (const n of ['elementFromPoint', 'elementsFromPoint']) wrap(Document.prototype, n);
    wrap(window, 'getComputedStyle');
    const watch = (proto, names) => { for (const n of names) { const d = Object.getOwnPropertyDescriptor(proto, n); Object.defineProperty(proto, n, { ...d, get() { note(); return d.get.call(this); } }); } };
    watch(HTMLElement.prototype, ['offsetWidth', 'offsetHeight', 'offsetTop', 'offsetLeft', 'offsetParent']);
    watch(Element.prototype, ['clientWidth', 'clientHeight', 'scrollTop', 'scrollHeight']);
  });
  //: A look waits for a real frame's layout and a real task, which a busy machine did not reach between two steps (0 looks, 2026-12-23).
  for (let i = 0; i < MINUTES * 6; i++) { await page.clock.runFor(10000); await new Promise((r) => setTimeout(r, 60)); }
  const reads = await page.evaluate(() => window.__reads);
  //: A look is twelve seconds from its first read: its frame can come a ten second step after it was asked for (112 s and
  //: 122 s, one look, 2026-12-24). Reads that never pause still count as fifteen.
  let looks = 0; let from = -Infinity; const first = [];
  for (const [t, at] of reads) { if (t - from > 12000) { looks++; from = t; first.push(`${Math.round(t / 1000)}s ${at}`); } }
  const shown = await page.evaluate(() => Boolean(document.querySelector('#nm-buddy .nm-buddy-face')));
  await browser.close();
  return { reads: reads.length, looks, shown, first: first.slice(0, 40) };
}
(async () => {
  const kinds = (process.env.KINDS || ',off').split(',');
  //: The account is made before the pages open together: both made it on a new data folder, the one refused signed in a minute late,
  //: and the screensaver came up inside its three minutes (4 looks, 2026-12-26).
  const { browser } = await boot({ serviceWorkers: 'block' });
  await browser.close();
  const got = await Promise.all(kinds.map((k) => rest({}, k)));
  console.log(JSON.stringify(Object.fromEntries(kinds.map((k, i) => [k || 'default', got[i]]))));
})().catch((e) => { console.error(e.stack || e); process.exit(1); });
