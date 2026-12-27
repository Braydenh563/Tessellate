// The measure behind tests/test_screensaver_atlantis_1226.py: Atlantis in the running app. PART: `plan` the city by its
// seed, its script a frame, its rare events; `night` the tide of light; `still` reduced motion; `words` and `phone` the
// time over it as the camera goes on. Prints one JSON object. Env: BASE (the server), SWEEPS (scratchpad/ui-sweeps), PART.
const { boot } = require(process.env.SWEEPS + '/lib.js');

//: Runs in the page: the scene opened and its clockwork stopped, so a test turns it by hand.
function tools() {
  window.nap = (ms) => new Promise((go) => setTimeout(go, ms));
  window.open1 = async (seed, hour, more = {}) => {
    await ensureModule('screensaver');
    await screensaverDo('fetch', 'atlantis');
    const usual = await screensaverDo('read');
    Object.assign(screensaverScene, { seed, hold: ['fair'] });
    const layer = Object.assign(document.createElement('div'), { className: 'screensaver' });
    document.body.append(layer);
    const scene = screensaverScene(layer, { ...usual, scene: 'atlantis', hour, who: 'none', time: false, logo: false, moves: 'usual', ...more });
    await scene.ready;
    const { kit } = scene;
    //: Small, so an hour of it is turned in seconds and the script alone is timed.
    const small = () => { for (const stage of [kit.back, kit.front]) stage.size(160, 90, 1); };
    const go = (s) => { for (let i = 0; i < s * 5; i += 1) kit.once(0.2); };
    //: The picture on the back stage, small, as bytes.
    const look = () => {
      kit.once(0);
      const c = Object.assign(document.createElement('canvas'), { width: 160, height: 90 });
      const g = c.getContext('2d', { willReadFrequently: true });
      g.drawImage(kit.back.canvas || kit.back.gl.canvas, 0, 0, 160, 90);
      return g.getImageData(0, 0, 160, 90).data;
    };
    return { kit, scene, small, go, look, close: () => { scene.stop(); layer.remove(); } };
  };
  window.unlike = (a, b) => { let n = 0; for (let i = 0; i < a.length; i += 4) if (Math.abs(a[i] - b[i]) + Math.abs(a[i + 1] - b[i + 1]) + Math.abs(a[i + 2] - b[i + 2]) > 18) n += 1; return n / (a.length / 4); };
  //: The windows are in the great buildings, and a city opens on its avenue, which is kept clear of them: some way on, past the next one.
  window.amongHouses = (one) => { one.kit.cam.x += 7680; };
  //: How much of the picture is lit in the gold of the windows.
  window.gold = (a) => { let n = 0; for (let i = 0; i < a.length; i += 4) if (a[i] > a[i + 2] + 25 && a[i] > 80) n += 1; return n / (a.length / 4); };
}

async function plan() {
  const out = { cities: [], events: {} };
  const said = (kit) => { const all = []; kit.place.plan.home && all.push(kit.place.plan.home, kit.place.plan.other); return all.join(' '); };
  const views = [];
  for (const seed of [7, 7, 11, 23, 31]) {
    const one = await open1(seed, 'day');
    one.kit.halt(); one.small();
    views.push(one.look());
    out.cities.push(said(one.kit));
    if (views.length === 1) {
      const before = one.look();
      one.go(20);
      out.moved = unlike(before, one.look());
      const times = [];
      for (let i = 0; i < 400; i += 1) { const a = performance.now(); one.kit.once(0.05); times.push(performance.now() - a); }
      times.sort((a, b) => a - b);
      out.ms = +times[200].toFixed(2);
    }
    one.close();
    await nap(50);
  }
  //: What happens now and then, beside the same city at the same moment in which it does not: `soon` asks for it.
  const held = async (name, wait) => {
    const one = await open1(7, 'day');
    one.kit.halt(); one.small();
    one.kit.place.camera = () => {};
    if (name) one.kit.place.events[name].soon();
    one.go(wait);
    const view = one.look();
    one.close();
    await nap(50);
    return view;
  };
  for (const [name, wait] of [['whale', 20], ['falls', 7], ['ghost', 9]]) out.events[name] = unlike(await held('', wait), await held(name, wait));
  out.same = unlike(views[0], views[1]);
  out.others = [2, 3, 4].map((i) => unlike(views[0], views[i]));
  return out;
}

async function night() {
  const one = await open1(7, 'night');
  one.kit.halt(); one.small();
  amongHouses(one);
  one.kit.place.camera = () => {};
  //: A whole tide, there and back: how much gold there is every four seconds.
  const lit = [];
  for (let i = 0; i < 41; i += 1) { one.go(4); lit.push(gold(one.look())); }
  one.close();
  return { lit };
}

async function still() {
  const one = await open1(7, 'night');
  const quiet = one.kit.run.quiet;
  const t = one.kit.t;
  await nap(900);
  const stands = one.kit.t === t;
  one.small();
  amongHouses(one);
  const view = one.look();
  const tones = new Set();
  for (let i = 0; i < view.length; i += 4) tones.add(`${view[i] >> 4},${view[i + 1] >> 4},${view[i + 2] >> 4}`);
  const out = { quiet, stands, gold: gold(view), tones: tones.size };
  one.close();
  return out;
}

//: The ink of the time and of the date against each point of what is behind them, as the street goes by under them. The
//: darkest or lightest hundredth is left out: a bubble is not a ground.
async function words(page) {
  const out = {};
  for (const hour of ['dawn', 'day', 'dusk', 'night']) {
    const least = {};
    await page.evaluate(async (hour) => { window.now1 = await open1(7, hour, { time: true }); now1.kit.halt(); }, hour);
    for (let at = 0; at < 3; at += 1) {
      await page.evaluate(() => { now1.kit.cam.x += 900; now1.kit.place.camera = () => {}; for (let i = 0; i < 24; i += 1) now1.kit.once(0.25); });
      await page.waitForTimeout(3000);
      for (const sel of ['.screensaver-hours', '.screensaver-date']) {
        const spot = page.locator(`body > .screensaver ${sel}`).first();
        const ink = await spot.evaluate((el) => { const c = getComputedStyle(el).color; el.style.setProperty('color', 'transparent', 'important'); return c; });
        const shot = (await spot.screenshot()).toString('base64');
        await spot.evaluate((el) => el.style.removeProperty('color'));
        const ratio = await page.evaluate(async ([data, ink]) => {
          const image = new Image(); image.src = `data:image/png;base64,${data}`; await image.decode();
          const c = Object.assign(document.createElement('canvas'), { width: image.width, height: image.height });
          const g = c.getContext('2d');
          const lin = (v) => ((v /= 255) <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4);
          const light = (p, i) => 0.2126 * lin(p[i]) + 0.7152 * lin(p[i + 1]) + 0.0722 * lin(p[i + 2]);
          g.fillStyle = ink; g.fillRect(0, 0, 1, 1);
          const own = light(g.getImageData(0, 0, 1, 1).data, 0);
          g.drawImage(image, 0, 0);
          const px = g.getImageData(0, 0, c.width, c.height).data;
          const all = [];
          for (let i = 0; i < px.length; i += 4) { const l = light(px, i); all.push((Math.max(l, own) + 0.05) / (Math.min(l, own) + 0.05)); }
          all.sort((a, b) => a - b);
          return all[Math.floor(all.length * 0.01)];
        }, [shot, ink]);
        least[sel] = Math.min(least[sel] ?? 21, +ratio.toFixed(2));
      }
    }
    await page.evaluate(() => now1.close());
    out[hour] = least;
  }
  return out;
}

(async () => {
  const part = process.env.PART;
  const { browser, page } = await boot({ viewport: part === 'phone' ? { width: 390, height: 844 } : { width: 1366, height: 768 }, serviceWorkers: 'block', reducedMotion: part === 'still' ? 'reduce' : 'no-preference' });
  page.setDefaultTimeout(30000);
  const errors = [];
  page.on('pageerror', (e) => errors.push(e.message));
  await page.evaluate(tools);
  const out = ['words', 'phone'].includes(part) ? await words(page) : await page.evaluate({ plan, night, still }[part]);
  console.log(JSON.stringify({ [part]: out, errors }));
  await browser.close();
})().catch((e) => { console.error(e); process.exit(1); });
