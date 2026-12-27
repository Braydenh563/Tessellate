// The measure behind the battery savers' tests in tests/test_screensaver_travel_1223.py: twelve minutes of each new one,
// its own waits run by hand on a clock of our own, so nothing is waited for: how often it draws and what that costs, how
// dark it is, where its words stood, and whether another start is another picture. Prints one JSON object.
const { boot } = require(process.env.SWEEPS + '/lib.js');

async function measure(ids) {
  const out = {};
  const RealDate = Date;
  let ahead = 0;
  const from = new RealDate(2026, 9, 14, 21, 30).getTime();
  window.Date = class extends RealDate { constructor(...given) { super(...(given.length ? given : [from + ahead])); } static now() { return from + ahead; } };
  const usual = await screensaverDo('read');
  //: The most ice under the words' own box, as a share of white.
  const under = (view) => {
    const [el, box] = [view.querySelector('canvas'), view.querySelector('.screensaver-saver')];
    const [, x, y] = box.style.transform.match(/translate\((-?\d+)px, (-?\d+)px\)/).map(Number);
    const by = el.width / el.offsetWidth;
    const { data } = el.getContext('2d').getImageData(x * by, y * by, box.offsetWidth * by, box.offsetHeight * by);
    return data.reduce((most, v, i) => (i % 4 === 3 ? Math.max(most, v / 255) : most), 0);
  };
  for (const id of ids) {
    await screensaverDo('fetch', id);
    const starts = [];
    const found = { placed: 0, dark: 0, loops: 0 };
    for (const start of [0, 1]) {
      ahead = start * 3600000 * 5;
      const layer = Object.assign(document.createElement('div'), { className: 'screensaver' });
      const view = Object.assign(document.createElement('div'), { className: 'screensaver-view' });
      layer.append(view); document.body.append(layer);
      const due = new Map();
      const run = { on: true, quiet: false, later: (name, ms, fn) => due.set(name, [ahead + ms, fn]) };
      const kit = { layer, view, rec: { ...usual, scene: id }, run, pace: { frames: 0, ms: 0 }, tint: (c) => c };
      let frames = 0; const real = requestAnimationFrame; window.requestAnimationFrame = (fn) => { frames += 1; return real(fn); };
      await screensaverPaint.savers[id](kit);
      const drawn = [...view.querySelectorAll('canvas')].map((el) => el.toDataURL()).join('');
      starts.push(drawn);
      const at = new Set(), end = ahead + 12 * 60000;
      for (let guard = 0; guard < 2000; guard += 1) {
        const [name, [when, fn]] = [...due].sort((a, b) => a[1][0] - b[1][0])[0];
        if (when > end) break;
        due.delete(name); ahead = when; fn();
        for (const box of view.querySelectorAll('.screensaver-saver')) at.add(box.style.transform);
        //: How much of the bright flake's way down meets the time.
        if (id === 'leaf') for (const el of view.querySelectorAll('canvas')) if (el.style.opacity === '1' && el.getAnimations().length) {
          const box = view.querySelector('.screensaver-saver'); const [x, y] = box.style.transform.match(/-?\d+/g).map(Number); const size = el.offsetWidth;
          const on = el.getAnimations()[0].effect.getKeyframes().filter((one) => { const [a, b] = (one.transform || '').match(/-?\d+/g)?.map(Number) || [-9999, 0]; return a < x + box.offsetWidth && a + size > x && b < y + box.offsetHeight && b + size > y; });
          found.met = Math.max(found.met || 0, on.length);
        }
        if (['frost', 'windows'].includes(id) && name === 'clock') found.iced = Math.max(found.iced || 0, under(view));
      }
      const lit = [...view.querySelectorAll('canvas')].reduce((sum, el) => { const { data } = el.getContext('2d').getImageData(0, 0, el.width, el.height); let s = 0; for (let i = 0; i < data.length; i += 4) s += (data[i] + data[i + 1] + data[i + 2]) / 765 * data[i + 3] / 255; return sum + s * (el.offsetWidth * el.offsetHeight) / (el.width * el.height); }, 0);
      window.requestAnimationFrame = real;
      Object.assign(found, { placed: at.size, boxes: view.querySelectorAll('.screensaver-saver').length, dark: +(lit / (innerWidth * innerHeight)).toFixed(4), perMinute: +(kit.pace.frames / 12).toFixed(1), ms: +(kit.pace.ms / (12 * 60)).toFixed(4), loops: frames });
      layer.remove();
    }
    out[id] = { ...found, differs: starts[0] !== starts[1] };
  }
  window.Date = RealDate;
  const { moonAge, moonNext, moonName, starHour, wordsAt, LETTERS } = screensaverPaint.quietSums;
  const at = (...given) => Date.UTC(...given);
  const read = (h, m) => { const lit = wordsAt(new Date(2026, 0, 1, h, m)).map((one) => one.split(':')); return [lit.every(([row, word]) => LETTERS[row].includes(word)), lit.map((one) => one[1]).join(' ')]; };
  //: The moon's face is painted once: a later phase is that picture again with its dark side cut away.
  const P = screensaverPaint, shapes = CanvasRenderingContext2D.prototype.arc;
  let drawn = 0;
  P.moon(0.3, 90);
  CanvasRenderingContext2D.prototype.arc = function (...given) { drawn += 1; return shapes.apply(this, given); };
  P.moon(0.7, 90);
  CanvasRenderingContext2D.prototype.arc = shapes;
  out.sums = {
    again: drawn,
    //: New at the eclipses of 2024-04-08 and 2026-08-12, full at the eclipse of 2025-03-14.
    new: [moonAge(at(2024, 3, 8, 18, 21)), moonAge(at(2026, 7, 12, 17, 37))], full: moonAge(at(2025, 2, 14, 6, 55)),
    next: (moonNext(at(2025, 2, 1), 0.5) - at(2025, 2, 14, 6, 55)) / 60000, name: [0, 0.1, 0.25, 0.4, 0.5, 0.6, 0.75, 0.9].map(moonName),
    day: (starHour(new Date(at(2026, 0, 2))) - starHour(new Date(at(2026, 0, 1))) + 24) % 24,
    words: [read(16, 0), read(16, 9), read(16, 30), read(16, 47), read(23, 58), read(12, 25)],
  };
  return out;
}

(async () => {
  const { browser, page } = await boot({ viewport: { width: 1920, height: 1080 }, serviceWorkers: 'block' });
  const ids = await page.evaluate(async () => { await screensaverDo('fetch', 'clock'); return screensaverScenes.filter((one) => one.files.includes('quiet') || one.id === 'frost').map((one) => one.id); });
  const out = await page.evaluate(measure, ids);
  //: Turned while it runs: a saver is made again for the size the window has now, and its time stays in it.
  out.turned = {};
  for (const id of ['frost', 'line', 'windows', 'moon', 'still']) {
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.evaluate(async (scene) => { await screensaverDo('fetch', scene); await screensaverDo('set', { scene, time: true }); await screensaverDo('start'); while (!document.querySelector('body > .screensaver[data-ready]')) await new Promise((r) => setTimeout(r, 50)); }, id);
    const before = await page.evaluate(() => document.querySelectorAll('body > .screensaver .screensaver-saver').length);
    await page.setViewportSize({ width: 390, height: 844 }); await page.waitForTimeout(1500);
    out.turned[id] = await page.evaluate(() => {
      const view = document.querySelector('body > .screensaver .screensaver-view');
      const inside = (el) => { const box = el.getBoundingClientRect(); return box.left >= -1 && box.right <= innerWidth + 1 && box.top >= -1 && box.bottom <= innerHeight + 1; };
      return {
        times: view.querySelectorAll('.screensaver-saver').length, inside: [...view.querySelectorAll('.screensaver-saver')].every(inside),
        shapes: [...view.querySelectorAll('canvas')].map((el) => +((el.width / el.height) / (el.offsetWidth / el.offsetHeight)).toFixed(2)),
      };
    });
    out.turned[id].before = before;
    await page.evaluate(async () => { screensaverDo('end'); await new Promise((r) => setTimeout(r, 900)); });
  }
  await browser.close();
  console.log(JSON.stringify(out));
})().catch((error) => { console.error(error); process.exit(1); });
