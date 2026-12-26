// The measure behind tests/test_screensaver_orbit_1226.py: Above the Earth in the real app. Prints one JSON object. Env:
// BASE (the server), SWEEPS (scratchpad/ui-sweeps).
const { boot } = require(process.env.SWEEPS + '/lib.js');

//: Runs in the page: the scene opened as `rec` asks and held, with what its middle is as bytes.
const HELPERS = () => {
  window.opened = async (how = {}) => {
    const usual = await screensaverDo('read');
    screensaverScene.seed = 7;
    const layer = Object.assign(document.createElement('div'), { className: 'screensaver' });
    document.body.append(layer);
    const scene = screensaverScene(layer, { ...usual, scene: 'orbit', hour: 'day', who: 'none', time: false, logo: false }, how);
    await scene.ready;
    scene.kit.halt();
    return { scene, kit: scene.kit, layer, close: () => { scene.stop(); layer.remove(); } };
  };
  //: The middle of it, clear of what floats in the room. Read in the turn it is drawn in.
  window.pixels = (canvas) => {
    const c = Object.assign(document.createElement('canvas'), { width: 64, height: 36 });
    const ctx = c.getContext('2d');
    const [w, h] = [canvas.width, canvas.height];
    ctx.drawImage(canvas, w * 0.36, h * 0.3, w * 0.28, h * 0.4, 0, 0, 64, 36);
    return [...ctx.getImageData(0, 0, 64, 36).data].filter((_, i) => i % 4 !== 3);
  };
  window.mean = (list) => list.reduce((sum, v) => sum + v, 0) / list.length;
  window.apart = (a, b) => Math.max(...a.map((v, i) => Math.abs(v - b[i])));
};

(async () => {
  const { browser, page } = await boot({ viewport: { width: 800, height: 450 }, serviceWorkers: 'block' });
  const out = {};
  let asked = 0;
  page.on('request', (one) => { asked += one.url().includes('/vendor/natural-earth/') ? 1 : 0; });
  await page.evaluate(HELPERS);
  await page.evaluate(() => ensureModule('screensaver'));
  out.asked = { open: asked };
  //: The app is not there when the scene is asked for, and is a moment after.
  await page.route('**/vendor/natural-earth/*.webp', (route) => route.abort());
  out.without = await page.evaluate(async () => {
    await screensaverDo('set', { scene: 'orbit' });
    const threw = await screensaverDo('start').then(() => false, () => true);
    return { up: Boolean(document.querySelector('body > .screensaver')), threw };
  });
  await page.unroute('**/vendor/natural-earth/*.webp');
  const before = asked;
  out.with = await page.evaluate(() => screensaverDo('fetch', 'orbit').then(() => true, () => false));
  out.asked.scene = asked - before;

  Object.assign(out, await page.evaluate(async () => {
    const got = {};
    const { kit, close } = await opened();
    const { place } = kit;
    //: Straight over the middle of Africa, at its noon and at its midnight.
    const over = (ms) => {
      place.S.held = { ms, lat: 0.1, lon: 0.35, far: 0.6 };
      kit.run.quiet = true;
      kit.once(0);
      return mean(pixels(kit.back.canvas));
    };
    got.noon = over(Date.UTC(2026, 2, 20, 10, 45));
    got.midnight = over(Date.UTC(2026, 2, 20, 22, 45));
    //: How often the Earth's own words are drawn with, a frame.
    const stage = kit.back;
    const draw = stage.draw;
    let drawn = 0;
    stage.draw = function (name, ...rest) { if (name === 'orbit') drawn += 1; return draw.call(this, name, ...rest); };
    const count = (fn) => { drawn = 0; fn(); return drawn; };
    kit.run.quiet = false;
    kit.once(0);
    while (stage.rounds.orbit.part) kit.once(0);
    place.S.held.ms = Date.UTC(2026, 2, 20, 10, 45);
    const were = pixels(stage.canvas);
    const seen = [];
    const each = [];
    do {
      each.push(count(() => kit.once(0)));
      seen.push(apart(were, pixels(stage.canvas)));
    } while (stage.rounds.orbit.part);
    got.parts = { perFrame: Math.max(...each), still: each.length, between: Math.max(...seen.slice(0, -1)), whole: seen.at(-1) };
    close();
    got.freed = [kit.back.gl.isContextLost(), kit.front.gl.isContextLost()];
    return got;
  }));

  //: Reduced motion: one picture, and no frame asked for after it.
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.waitForFunction(() => matchMedia('(prefers-reduced-motion: reduce)').matches);
  out.quiet = await page.evaluate(async () => {
    const { kit, close } = await opened();
    kit.place.S.held = { ms: Date.UTC(2026, 5, 10, 7, 30) };
    kit.once(0);
    const frames = kit.pace.frames;
    kit.go();
    kit.once(0);
    const first = pixels(kit.back.canvas);
    await new Promise((go) => setTimeout(go, 600));
    const loops = kit.pace.frames - frames - 1;
    kit.once(0);
    const moved = apart(first, pixels(kit.back.canvas));
    close();
    return { loops, moved };
  });
  await page.emulateMedia({ reducedMotion: 'no-preference' });
  await page.waitForFunction(() => !matchMedia('(prefers-reduced-motion: reduce)').matches);

  //: The card takes the picture away and gives it back.
  Object.assign(out, await page.evaluate(async () => {
    const { kit, close } = await opened();
    kit.place.S.held = { ms: Date.UTC(2026, 2, 20, 10, 45), lat: 0.1, lon: 0.35, far: 0.6 };
    const now = () => { for (let i = 0; i < 6; i += 1) kit.once(0); return mean(pixels(kit.back.canvas)); };
    const got = { before: now() };
    const held = [kit.back, kit.front].map((stage) => stage.gl.getExtension('WEBGL_lose_context'));
    const until = async (what) => { for (let i = 0; i < 300 && !what(); i += 1) await new Promise((go) => setTimeout(go, 50)); return what(); };
    held.forEach((one) => one.loseContext());
    got.lost = await until(() => Boolean(kit.back.lost && kit.front.lost));
    held.forEach((one) => one.restoreContext());
    await until(() => !kit.back.lost && !kit.front.lost && !kit.remaking);
    kit.halt();
    await until(() => now() > got.before * 0.9);
    got.back = now();
    close();
    return got;
  }));
  await browser.close();
  process.stdout.write(`\n${JSON.stringify(out)}\n`);
})().catch((error) => { console.error(error); process.exit(1); });
