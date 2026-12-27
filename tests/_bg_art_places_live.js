// What tests/test_bg_art_places_1223.py reads: the screensaver's scenes as animated backgrounds, and their choices.
// PART is a list of styles with a look ("faces,moon:dark"), or "choices". Prints one JSON object.
const { boot } = require(process.env.SWEEPS + '/lib.js');
const PART = process.env.PART;

async function styles(page, ids, mode) {
  await page.evaluate((mode) => { // the notebook's copy of another part's choices is taken off first
    for (const key of ['bg-turn', 'bg-mix', 'bg-face', 'bg-colours']) prefs.remove(key);
    prefs.set('theme', mode); prefs.set('bg-intensity', '100'); prefs.set('bgArt', 'on'); applyAppearance(); }, mode);
  const out = {};
  for (const id of ids) {
    await page.evaluate((id) => { prefs.set('bg-style', id); startBgArt.drawn = null; startBgArt(); }, id);
    const up = await page.waitForFunction((id) => { const all = document.querySelectorAll('.bg-art-layer'); return all.length === 1 && all[0].dataset.kind === id && all[0].dataset.read && !all[0].getAnimations().length; }, id, { timeout: 20000 }).catch(() => null);
    if (!up) { out[id] = null; continue; }
    //: The page as it is seen, with everything but the background gone, and then without that.
    const hide = (layer) => page.evaluate((layer) => {
      const put = (el, value) => { el.style.setProperty('transition', 'none', 'important'); el.style.setProperty('visibility', value, 'important'); };
      for (const el of document.body.children) { if (el.matches('.bg-art-layer')) put(el, layer); else el.style.setProperty('display', 'none', 'important'); }
      return new Promise((painted) => requestAnimationFrame(() => requestAnimationFrame(painted))); // a loaded machine's shot is else of the frame before
    }, layer);
    await hide('visible'); const seen = (await page.screenshot()).toString('base64');
    await hide('hidden'); const bare = (await page.screenshot()).toString('base64');
    //: "View background": the same, as it is painted, and back.
    let whole = null;
    if (['home', 'moon', 'leaf', 'windows'].includes(id) && mode === 'dark') {
      const watch = (on) => page.evaluate((on) => window.dispatchEvent(new CustomEvent('background-watched', { detail: on })), on);
      await watch(true); await page.waitForTimeout(400); await hide('visible'); whole = (await page.screenshot()).toString('base64'); await watch(false);
    }
    out[id] = await page.evaluate(async (shots) => {
      const lin = (v) => ((v /= 255) <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4);
      const light = (c, i = 0) => 0.2126 * lin(c[i]) + 0.7152 * lin(c[i + 1]) + 0.0722 * lin(c[i + 2]);
      const canvas = Object.assign(document.createElement('canvas'), { width: 96, height: 60 });
      const g = canvas.getContext('2d', { willReadFrequently: true });
      const load = async (shot) => { const image = new Image(); image.src = `data:image/png;base64,${shot}`; await image.decode(); return image; };
      const [shown, without] = [await load(shots[0]), await load(shots[1])];
      g.drawImage(shown, 0, 0, 96, 60);
      const seen = g.getImageData(0, 0, 96, 60).data;
      //: How much of the page has something of the picture on it, dot for dot: a line is thinner than a cell of the small one.
      const whole = Object.assign(document.createElement('canvas'), { width: 1440, height: 900 }).getContext('2d', { willReadFrequently: true });
      whole.drawImage(shown, 0, 0); whole.globalCompositeOperation = 'difference'; whole.drawImage(without, 0, 0);
      const other = whole.getImageData(0, 0, 1440, 900).data;
      let inked = 0;
      for (let i = 0; i < other.length; i += 4) if (other[i] + other[i + 1] + other[i + 2] > 12) inked += 1;
      g.fillStyle = getComputedStyle(document.body).getPropertyValue('--muted'); g.fillRect(0, 0, 1, 1);
      const words = light(g.getImageData(0, 0, 1, 1).data);
      //: How much there is to see: how far the page's lights and darks lie apart.
      const greys = (from) => Array.from({ length: from.length / 4 }, (_, i) => 0.21 * from[i * 4] + 0.72 * from[i * 4 + 1] + 0.07 * from[i * 4 + 2]);
      const all = greys(seen); const mean = all.reduce((a, b) => a + b, 0) / all.length;
      const spread = Math.sqrt(all.reduce((a, b) => a + (b - mean) ** 2, 0) / all.length);
      const top = Math.max(...all); let alone = null;
      if (shots[2]) { const c = Object.assign(document.createElement('canvas'), { width: 96, height: 60 }).getContext('2d'); c.drawImage(await load(shots[2]), 0, 0, 96, 60); alone = Math.max(...greys(c.getImageData(0, 0, 96, 60).data)); }
      let least = 99;
      for (let i = 0; i < seen.length; i += 4) {
        const under = light(seen, i);
        least = Math.min(least, (Math.max(under, words) + 0.05) / (Math.min(under, words) + 0.05));
      }
      return { opacity: Number(getComputedStyle(document.querySelector('.bg-art-layer')).opacity), spread: +spread.toFixed(1), top: Math.round(top), alone: alone && Math.round(alone), contrast: +least.toFixed(2), inked: +(inked / (other.length / 4)).toFixed(4) };
    }, [seen, bare, whole]);
  }
  return out;
}

async function choices(page) {
  const out = await page.evaluate(() => {
    const kit = window.BgArtKit;
    const all = ['a', 'b', 'c', 'd', 'e'];
    const run = Array.from({ length: 40 }, (_, n) => kit.turned(n, all));
    return {
      rounds: Array.from({ length: 8 }, (_, n) => new Set(run.slice(n * 5, n * 5 + 5)).size),
      twice: run.filter((one, n) => one === run[n - 1]).length,
      same: kit.turned(12345, all) === kit.turned(12345, all),
      hours: [kit.sceneHour('look', true), kit.sceneHour('look', false), kit.sceneHour('dusk', false)],
    };
  });
  await page.evaluate(() => { prefs.set('bgArt', 'on'); prefs.set('bg-style', 'faces'); applyAppearance(); startBgArt(); return openSettingsModal('appearance'); });
  await page.waitForSelector('#bg-art-style', { state: 'attached' });
  await page.evaluate(() => { const fold = document.querySelector('#bg-art-style').closest('details'); fold.open = true; });
  await page.waitForSelector('.bg-style-card');
  const wait = (ms) => page.waitForTimeout(ms);
  const rows = () => page.evaluate(() => ['bg-hour', 'bg-sky', 'bg-year', 'bg-face', 'bg-colours', 'bg-pace', 'bg-mix', 'bg-another', 'bg-as-screensaver'].filter((id) => !document.getElementById(id).closest('.hidden')));
  const pick = (id, value) => page.evaluate(([id, value]) => { const el = document.getElementById(id); el.value = value; el.dispatchEvent(new Event('change', { bubbles: true })); }, [id, value]);
  const press = (id) => page.evaluate((id) => document.getElementById(id).click(), id);
  const card = async (id) => { await page.evaluate((id) => document.querySelector(`[data-bg-style="${id}"]`).click(), id); await page.waitForFunction((id) => startBgArt.style === id, id); await wait(60); };
  const pref = (id) => page.evaluate((id) => prefs.get(id, null), id);
  const picture = () => page.evaluate(async () => { for (let i = 0; i < 200; i += 1) { const l = [...document.querySelectorAll('.bg-art-layer')].at(-1); if (l?.dataset.read) return [...l.querySelectorAll('canvas')].map((c) => c.toDataURL()).join(''); await new Promise((go) => setTimeout(go, 50)); } return ''; });
  out.groups = await page.evaluate(() => [...document.querySelectorAll('.bg-style-kind')].map((part) => [part.getAttribute('aria-label'), [...part.querySelectorAll('.bg-style-card')].map((one) => [one.dataset.bgStyle, BG_ART_COST[one.dataset.bgStyle]])]));
  //: Two presses in one go: each marks its card there and then, asks the page nothing about where things are and puts
  //: nothing in it; the second is the one that is drawn.
  out.press = await page.evaluate(async () => {
    await new Promise((go) => setTimeout(go, 600));
    const asked = []; const undo = [];
    const spy = (on, name) => { const was = on[name]; on[name] = function (...given) { asked.push(name); return was.apply(this, given); }; undo.push(() => { on[name] = was; }); };
    spy(Element.prototype, 'getBoundingClientRect'); spy(window, 'getComputedStyle'); spy(document, 'elementFromPoint'); spy(HTMLCanvasElement.prototype, 'getContext');
    const made = []; const run = window.bgArtRun; window.bgArtRun = (o) => { made.push(o.style); return run(o); };
    const at = (id) => document.querySelector(`[data-bg-style="${id}"]`);
    at('rain').click(); const first = at('rain').getAttribute('aria-pressed');
    at('dusk').click(); const second = [at('rain').getAttribute('aria-pressed'), at('dusk').getAttribute('aria-pressed')];
    const inPress = [...asked, ...made]; undo.forEach((fn) => fn());
    await new Promise((go) => setTimeout(go, 500)); window.bgArtRun = run;
    return { first, second, inPress, made, up: startBgArt.style };
  });
  //: The quiet text over one drawn on a plain canvas, and once there is none.
  //: As it is drawn, and as the theme has it: how far each one's light is from the full ink's, and what the body wears.
  const words = () => page.evaluate(() => {
    const g = Object.assign(document.createElement('canvas'), { width: 1, height: 1 }).getContext('2d', { willReadFrequently: true });
    const light = (host, name) => {
      const at = document.createElement('i'); at.style.color = `var(${name})`; host.append(at);
      g.fillStyle = getComputedStyle(at).color; at.remove(); g.fillRect(0, 0, 1, 1);
      const [r, b, c] = [...g.getImageData(0, 0, 1, 1).data].map((v) => { const s = v / 255; return s <= 0.04045 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4; });
      return 0.2126 * r + 0.7152 * b + 0.0722 * c;
    };
    const short = (host) => Math.abs(light(host, '--muted') - light(host, '--ink'));
    return { over: short(document.body), theme: short(document.documentElement), worn: document.body.style.getPropertyValue('--muted') };
  });
  await card('rain');
  await page.waitForFunction(() => document.body.style.getPropertyValue('--muted'), null, { timeout: 8000 }).catch(() => null); // the shade comes with the new picture, once it is built
  out.words = [await words()];
  await page.evaluate(() => stopBgArt()); out.words.push(await words()); await page.evaluate(() => startBgArt());
  out.rows = {};
  for (const id of ['wander', 'mycelium', 'faces', 'moon', 'year', 'home']) { await card(id); await wait(150); out.rows[id] = await rows(); }
  await card('turning'); const first = await picture(); await press('bg-another'); await wait(400); out.another = first !== await picture();
  await card('faces'); await pick('bg-face', 'hands'); await wait(300); const hands = await picture();
  await pick('bg-face', 'leaves'); await wait(300); out.face = [await pref('bg-face'), hands !== await picture()];
  await pick('bg-turn', 'hour'); await wait(200);
  out.mix = await page.evaluate(() => [document.querySelectorAll('#bg-mix input').length, document.querySelectorAll('#bg-mix input:checked').length, BG_ART_STYLES.length]);
  await page.evaluate(() => { for (const tick of document.querySelectorAll('#bg-mix input')) if (tick.checked && !['moon', 'year'].includes(tick.value)) tick.click(); });
  await wait(300); out.two = [await pref('bg-mix'), await page.evaluate(() => startBgArt.style)];
  //: On to the other of the two ticked.
  const next = () => page.evaluate(() => [document.getElementById('bg-another').textContent, startBgArt.style]);
  const [said, before] = await next(); await press('bg-another'); await wait(400); out.next = [said, before !== (await next())[1]];
  await page.evaluate(() => { for (const tick of document.querySelectorAll('#bg-mix input:checked')) tick.click(); });
  out.kept = await page.evaluate(() => document.querySelectorAll('#bg-mix input:checked').length);
  out.marked = await page.evaluate(() => [...document.querySelectorAll('.bg-style-card.active')].map((one) => one.dataset.bgStyle === startBgArt.style));
  await page.evaluate(() => { prefs.remove('bg-turn'); prefs.set('bgArt', 'off'); applyAppearance(); });
  out.shuffle = [];
  const turn = async (how) => { await page.evaluate((how) => shuffleBackground(how), how); await wait(300); return [await pref('bg-turn'), await page.evaluate(() => bgArtOn()), await page.evaluate(() => startBgArt.style)]; };
  for (let i = 0; i < 2; i += 1) out.shuffle.push(await turn('switch'));
  //: And another one now, with the timer off and on: never the one already up, and the timer keeps its pace.
  out.another_now = [];
  //: The picks are given: five by chance left one of the three out in one run of sixteen.
  await page.evaluate(() => { window.realChance = Math.random; });
  for (const timer of ['never', 'quarter']) {
    await page.evaluate((timer) => { prefs.set('bg-turn', timer); prefs.set('bg-mix', 'moon year faces'); startBgArt(); }, timer); await wait(300);
    const shown = [await page.evaluate(() => startBgArt.style)];
    for (let i = 0; i < 5; i += 1) { await page.evaluate((v) => { Math.random = () => v; }, [0.1, 0.1, 0.9, 0.1, 0.9][i]); shown.push((await turn('next'))[2]); }
    out.another_now.push([await pref('bg-turn'), shown]);
  }
  await page.evaluate(() => { Math.random = window.realChance; });
  //: One fades into the next: both are up for the while it takes, and only one afterwards.
  await page.evaluate(() => { prefs.set('bg-turn', 'never'); prefs.set('bg-style', 'waves'); startBgArt(); }); await wait(1500);
  out.fade = await page.evaluate(async () => {
    prefs.set('bg-style', 'aurora'); startBgArt();
    const seen = []; const until = performance.now() + 4000;
    while (performance.now() < until) { const all = [...document.querySelectorAll('.bg-art-canvas')]; seen.push(all.map((el) => [el.classList.contains('is-leaving'), Number(getComputedStyle(el).opacity)])); await new Promise((go) => setTimeout(go, 40)); if (seen.length > 5 && all.length === 1 && seen.some((one) => one.length === 2)) break; }
    return { empty: seen.filter((one) => !one.length).length, both: seen.filter((one) => one.length === 2 && one.some(([leaving]) => leaving)).length, left: seen.at(-1).length };
  });
  //: The ribbons that write themselves lose their old ink without a step in the light.
  await page.evaluate(() => { prefs.set('theme', 'dark'); prefs.set('bg-style', 'wander'); applyAppearance(); startBgArt(); }); await wait(1500);
  out.step = await page.evaluate(async () => {
    const g = Object.assign(document.createElement('canvas'), { width: 90, height: 60 }).getContext('2d', { willReadFrequently: true });
    let last = 0; let most = 0;
    for (let i = 0; i < 50; i += 1) {
      g.clearRect(0, 0, 90, 60); g.drawImage(document.getElementById('bg-art-canvas'), 0, 0, 90, 60);
      const dots = g.getImageData(0, 0, 90, 60).data; let light = 0;
      for (let k = 0; k < dots.length; k += 4) light += (dots[k] + dots[k + 1] + dots[k + 2]) * dots[k + 3];
      if (last) most = Math.max(most, (last - light) / last);
      last = light; await new Promise((go) => setTimeout(go, 100));
    }
    return most;
  });
  await page.evaluate(() => { prefs.remove('bg-mix'); prefs.set('bg-turn', 'never'); startBgArt(); });
  await pick('bg-turn', 'quarter'); await wait(200); out.quarter = await pref('bg-turn');
  await card('moon'); out.picked = [await pref('bg-turn'), await page.evaluate(() => startBgArt.style)];
  await press('bg-as-screensaver'); await wait(400); out.saver = await page.evaluate(async () => (await screensaverDo('read')).scene);
  await pick('bg-face', 'dots'); await press('bg-reset');
  //: The reset asks what to keep (`askReset`): everything stays ticked and goes.
  await page.locator('.confirm-overlay button', { hasText: /^Reset/ }).click(); await wait(200);
  out.reset = await page.evaluate(() => ['bg-style', 'bg-face', 'bg-mix', 'bg-turn'].filter((key) => prefs.has(key)));
  out.off = await page.evaluate(() => document.getElementById('bg-reset').disabled);
  out.notices = await page.evaluate(() => [...document.querySelectorAll('.toast')].map((one) => one.textContent.trim()));
  //: The reset's own Undo: the pick a moment before may still raise its notice beside it.
  await page.evaluate(() => [...document.querySelectorAll('.toast')].find((one) => /back to its defaults/.test(one.textContent)).querySelector('button').click()); await wait(200);
  out.undone = [await pref('bg-style'), await pref('bg-face')];
  //: The other way: the screensaver's scene behind the app.
  await page.evaluate(async () => { await screensaverDo('set', { scene: 'windows' }); await screensaverDo('settings'); });
  await page.waitForSelector('#screensaver-behind', { state: 'attached' }); await wait(500);
  await press('screensaver-behind'); await wait(500); out.behind = [await pref('bg-style'), await page.evaluate(() => startBgArt.style)];
  return out;
}

//: A saver behind the page draws once a minute or less, and not at all once it is stopped or put to sleep.
async function quiet(page) {
  return page.evaluate(async () => {
    const out = {};
    const RealSet = window.setTimeout; const RealDate = Date; let ahead = 0;
    const from = new RealDate(2026, 9, 14, 21, 30).getTime();
    for (const { id } of screensaverScenes.filter((one) => one.behind && BgArtKit.quiet.has(one.id))) {
      await screensaverDo('fetch', id);
      const layer = Object.assign(document.createElement('div'), { className: 'bg-art-layer' });
      layer.style.cssText = 'position:fixed;inset:0'; document.body.append(layer);
      const due = new Map(); let n = 0; ahead = 0; let frames = 0;
      const realFrame = window.requestAnimationFrame; const realClear = window.clearTimeout;
      window.Date = class extends RealDate { constructor(...given) { super(...(given.length ? given : [from + ahead])); } static now() { return from + ahead; } };
      window.setTimeout = (fn, ms) => { n += 1; due.set(-n, [ahead + (ms || 0), fn]); return -n; };
      window.clearTimeout = (one) => (due.delete(one) ? undefined : realClear(one));
      window.requestAnimationFrame = (fn) => { frames += 1; return window.setTimeout(() => fn(from + ahead), 16); };
      const t0 = performance.now(); let runs = 0; let asleep = 0;
      const it = BgArtKit.quiet.mount(id, layer, { dark: true, how: {}, seed: 1 }, false, () => {});
      const first = performance.now() - t0; const t1 = performance.now();
      const go = (until) => { let count = 0; for (let guard = 0; guard < 20000 && due.size; guard += 1) { const [key, [when, fn]] = [...due].sort((a, b) => a[1][0] - b[1][0])[0]; if (when > until) break; due.delete(key); ahead = when; fn(); count += 1; } return count; };
      try {
        runs = go(10 * 60000);
        const ms = performance.now() - t1;
        it.wake(false); asleep = go(ahead + 10 * 60000);
        it.wake(true); it.stop();
        //: Where the last of them lie at the foot: how near two of them come, 1 being edge to edge.
        const lie = id === 'leaf' ? [...layer.querySelectorAll('.screensaver-view > *')].slice(-9).map((el) => [Number(el.style.transform.match(/translate\((-?[\d.]+)px/)[1]) + el.offsetWidth / 2, el.offsetWidth]).sort((a, b) => a[0] - b[0]) : [];
        const beside = lie.length ? [Math.min(...lie.slice(1).map(([x, wide], i) => (x - lie[i][0]) / ((wide + lie[i][1]) / 2))), lie.length] : null;
        out[id] = { beside, runs, frames, first: +first.toFixed(1), perSecond: +(ms / 600).toFixed(4), asleep, left: due.size };
      } finally { window.setTimeout = RealSet; window.clearTimeout = realClear; window.requestAnimationFrame = realFrame; window.Date = RealDate; layer.remove(); }
    }
    return out;
  });
}

//: A place is drawn in a thread of its own (L-general-5704, 5705): the page is free while it is built and while it moves.
async function apart(page) {
  const out = {};
  const threads = () => page.workers().filter((one) => /screensaver-worker/.test(one.url())).length;
  const up = (id) => page.waitForFunction((id) => { const all = [...document.querySelectorAll('.bg-art-layer')]; return all.length === 1 && all[0].dataset.kind === id && all[0].dataset.read && !all[0].getAnimations().length; }, id, { timeout: 40000 }).then(() => true, () => false);
  const show = (id) => page.evaluate((id) => { prefs.set('bg-style', id); startBgArt.drawn = null; startBgArt(); }, id);
  const shot = async () => (await page.screenshot({ clip: { x: 0, y: 0, width: 1440, height: 900 } })).toString('base64');
  await page.evaluate(() => { for (const key of ['bg-turn', 'bg-mix', 'bg-colours']) prefs.remove(key); for (const [key, value] of Object.entries({ theme: 'dark', 'bg-intensity': '100', bgArt: 'on', 'bg-motion': 'moving', 'bg-pace': 'lively' })) prefs.set(key, value); applyAppearance(); });
  const alone = (on) => page.evaluate((on) => { for (const el of document.body.children) if (!el.matches('.bg-art-layer')) on ? el.style.setProperty('display', 'none', 'important') : el.style.removeProperty('display'); }, on);
  const cdp = await page.context().newCDPSession(page); await cdp.send('Performance.enable');
  const busy = async () => (await cdp.send('Performance.getMetrics')).metrics.find((one) => one.name === 'TaskDuration').value;
  for (const id of ['lake', 'pond']) {
    await show(id);
    const seen = await up(id); await page.waitForTimeout(600);
    const from = await busy(); const at = Date.now(); await page.waitForTimeout(3000); const load = ((await busy()) - from) / (Date.now() - at) * 1000;
    //: Only the background on the page, so that what differs between two pictures is it.
    await alone(true);
    const first = await shot(); await page.waitForTimeout(700);
    out[id] = { seen, canvases: await page.locator('.bg-art-layer canvas').count(), threads: threads(), load: +load.toFixed(3), moves: first !== await shot(), drawn: await page.evaluate(() => document.querySelector('.bg-art-layer').dataset.drawn) };
    if (id === 'pond') { // the window left for another: it rests, and goes on when it is back
      await page.evaluate(() => window.dispatchEvent(new Event('blur'))); await page.waitForTimeout(6000);
      const still = await shot(); await page.waitForTimeout(700); const rests = still === await shot();
      await page.evaluate(() => window.dispatchEvent(new Event('focus'))); await page.waitForTimeout(1500);
      out.blur = [rests, still !== await shot()];
    }
    await alone(false);
  }
  //: The window made smaller is told to the thread, once: counted by thread, as the last place may still be fading out on a busy machine.
  await page.evaluate(() => { const real = Worker.prototype.postMessage; window.toldSizes = []; Worker.prototype.postMessage = function (data, ...rest) { if (data?.act === 'size') window.toldSizes.push([this, data.value]); return real.call(this, data, ...rest); }; });
  await page.setViewportSize({ width: 1200, height: 800 }); await page.waitForFunction(() => window.toldSizes.length, null, { timeout: 20000 }).catch(() => {}); await page.waitForTimeout(600); out.sizes = await page.evaluate(() => [...Map.groupBy(window.toldSizes, ([thread]) => thread).values()].map((told) => told.map(([, size]) => size))); out.sizedThreads = threads(); await page.setViewportSize({ width: 1440, height: 900 });
  await page.evaluate(() => stopBgArt()); await page.waitForTimeout(800); out.stopped = threads();
  //: A browser that cannot hand a canvas to a thread has it drawn on the page, as before.
  await page.evaluate(() => { delete HTMLCanvasElement.prototype.transferControlToOffscreen; }); await show('meadow');
  out.without = [await up('meadow'), threads(), await page.locator('.bg-art-layer canvas').count()];
  return out;
}

//: The nebula's steepest step from one of its own dots to the next, and how light Marbled paper is as a screensaver.
async function looks(page) {
  const out = {};
  for (const mode of ['dark', 'light']) {
    await page.evaluate((mode) => { prefs.set('theme', mode); prefs.set('bgArt', 'on'); prefs.set('bg-style', 'constellation'); applyAppearance(); startBgArt.drawn = null; startBgArt(); }, mode);
    await page.waitForFunction((mode) => document.documentElement.dataset.mode === mode && document.querySelector('#bg-art-canvas:not(.is-leaving)')?.style.backgroundImage, mode);
    const river = await page.evaluate(async () => {
      const image = new Image(); image.src = document.querySelector('#bg-art-canvas').style.backgroundImage.slice(5, -2); await image.decode();
      const { width: w, height: h } = image; const g = Object.assign(document.createElement('canvas'), { width: w, height: h }).getContext('2d'); g.drawImage(image, 0, 0);
      const dots = g.getImageData(0, 0, w, h).data; const steps = [];
      for (let y = 0; y < h; y += 1) for (let x = 1; x < w; x += 1) steps.push(Math.abs(dots[(y * w + x) * 4 + 3] - dots[(y * w + x) * 4 - 1]));
      return steps.sort((a, b) => a - b)[Math.floor(steps.length * 0.99)];
    });
    //: How much of the sky is bright star, and how much of its fullest 40 pixels square mycelium covers, the worst of six.
    const bright = await page.evaluate(() => {
      const el = document.querySelector('#bg-art-canvas:not(.is-leaving)'); const d = el.getContext('2d').getImageData(0, 0, el.width, el.height).data; let n = 0;
      for (let i = 0; i < d.length; i += 4) n += (d[i] + d[i + 1] + d[i + 2]) * d[i + 3] > 150 * 255 ? 1 : 0;
      return n / (el.width * el.height) * 1e5;
    });
    const full = await page.evaluate(async () => {
      let most = 0;
      for (let turn = 0; turn < 6; turn += 1) {
        const el = document.createElement('canvas'); [el.width, el.height] = [1440, 900]; const g = el.getContext('2d');
        const p = { width: 1440, height: 900, drawingContext: g, canvas: el, random: (a, b) => (a === undefined ? Math.random() : b === undefined ? Math.random() * a : a + Math.random() * (b - a)), clear: () => g.clearRect(0, 0, 1440, 900) };
        const style = BgArtKit.BG_ART_BUILDERS.mycelium(p, { dark: true, baseHue: 220, density: 1, seedText: `grown ${turn}`, start: turn * 999, still: true });
        style.init(); style.settle();
        const d = g.getImageData(0, 0, 1440, 900).data;
        for (let y = 0; y + 40 <= 900; y += 20) for (let x = 0; x + 40 <= 1440; x += 20) {
          let n = 0; for (let b = 0; b < 40; b += 1) for (let a = 0; a < 40; a += 1) n += d[((y + b) * 1440 + x + a) * 4 + 3] > 40 ? 1 : 0;
          most = Math.max(most, n / 1600);
        }
      }
      return most;
    });
    await page.evaluate(async () => { await screensaverDo('set', { scene: 'marble' }); await screensaverDo('start'); });
    await page.waitForSelector('body > .screensaver [data-ready], body > .screensaver[data-ready]', { state: 'attached' }); await page.waitForTimeout(2500);
    const shot = (await page.screenshot()).toString('base64');
    const paper = await page.evaluate(async (shot) => {
      const image = new Image(); image.src = `data:image/png;base64,${shot}`; await image.decode();
      const g = Object.assign(document.createElement('canvas'), { width: 32, height: 20 }).getContext('2d'); g.drawImage(image, 0, 0, 32, 20);
      return g.getImageData(0, 0, 32, 20).data.reduce((sum, v, i) => sum + (i % 4 < 3 ? v : 0), 0) / (32 * 20 * 3);
    }, shot);
    out[mode] = { river, bright, full, paper: Math.round(paper), ink: await page.evaluate(() => document.querySelector('body > .screensaver [data-ink]')?.dataset.ink) };
    await page.evaluate(() => screensaverDo('end')); await page.waitForFunction(() => !document.querySelector('body > .screensaver'));
  }
  return out;
}

(async () => {
  const { browser, page } = await boot({ viewport: { width: 1440, height: 900 }, serviceWorkers: 'block' });
  const errors = []; page.on('pageerror', (e) => errors.push(e.message));
  page.setDefaultTimeout(15000);
  const [ids, mode] = PART.split(':');
  await page.evaluate(() => ensureModule('bgArt')); await page.waitForFunction(() => window.BgArtKit?.quiet && window.screensaverDo);
  const out = PART === 'choices' ? await choices(page) : PART === 'quiet' ? await quiet(page) : PART === 'apart' ? await apart(page) : PART === 'looks' ? await looks(page) : await styles(page, ids.split(','), mode);
  await browser.close();
  console.log(JSON.stringify({ [PART]: out, errors }));
})().catch((err) => { console.error(err); process.exit(1); });
