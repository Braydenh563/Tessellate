// L-general-8500: every doing of a generated companion (avatars-doings.js), three moments each, as contact sheets, and the
// main-thread cost of one running against standing still. Animations are sought, not waited for, so it takes about a minute.
// Env: KIND (a creature kind by its own id: a name is read for what it means, so SEED=Kraken draws an octopus), SEED (a name or figure to draw it as), ACTS (comma list), SHEET (acts per picture, 9), THEME=dark, COST=1 (cost only),
// POSE (stand|sit). Exits 1 when an act's prop is not shown or something is left behind after it.
const { boot, OUT, mainCpuMs } = require('./lib.js');
const THEME = process.env.THEME || 'light';
const POSE = process.env.POSE || 'stand';
const PER = Number(process.env.SHEET || 9);
const TAG = `${THEME}-${POSE}-${(process.env.KIND || process.env.SEED || 'me').replace(/\W+/g, '')}`;

(async () => {
  const { browser, page, ctx } = await boot({ viewport: { width: 1280, height: 800 }, scale: 3 });
  await page.evaluate(async ([seed, kind]) => {
    localStorage.removeItem('nm-buddy-spots');
    localStorage.setItem('nm-buddy-hint', 'done');
    prefs.set('avatar-buddy', kind ? 'custom' : 'me');
    if (kind) prefs.set('avatar-buddy-custom', JSON.stringify({ name: 'Doing', style: { kind } }));
    await ensureModule('characters');
    //: Another character in the corner: the screensaver's own override of whose seed it wears.
    if (seed) window.AvatarKit.nmb.guest = seed;
    syncNameMarkBuddy();
    lazyScript('/css/companion-doings-lazy.css');
    lazyScript('/js/avatars-doings.js');
  }, [process.env.SEED || '', process.env.KIND || '']);
  await page.waitForFunction(() => window.AvatarKit?.nmb?.doings && document.getElementById('nm-buddy'), null, { timeout: 20000 });
  await page.waitForTimeout(3000);
  //: A refused style or a markup parse error draws nothing and says so only here.
  await page.evaluate(() => {
    window.__refused = [];
    document.addEventListener('securitypolicyviolation', (e) => window.__refused.push(`${e.violatedDirective} ${e.sourceFile}:${e.lineNumber}`));
  });
  const place = () => page.evaluate(async (pose) => {
    const K = window.AvatarKit;
    const buddy = document.getElementById('nm-buddy');
    const bar = nameMarkBuddyLedges().bottom;
    K.nameMarkBuddyAct('');
    nameMarkBuddyMoveTo(buddy, { x: Math.round(innerWidth / 2), y: Math.round((bar ? bar.top : innerHeight) - 220), pose, kind: 'bar' }, true);
    await new Promise((r) => setTimeout(r, 900));
  }, POSE);
  await place();
  const all = await page.evaluate(() => Object.keys(window.AvatarKit.nmb.doings.acts));
  const acts = process.env.ACTS ? process.env.ACTS.split(',') : all;
  const fails = [];

  if (process.env.COST) {
    const measure = async (act) => {
      await page.evaluate((a) => window.AvatarKit.nameMarkBuddyAct(a, 60000), act);
      await page.waitForTimeout(2000);
      const a = await mainCpuMs(browser);
      await page.waitForTimeout(6000);
      return Math.round(((await mainCpuMs(browser)) - a) / 6 * 10) / 10;
    };
    const out = {};
    for (const act of ['', ...acts]) out[act || 'standing'] = await measure(act);
    console.log('main thread ms a second:', JSON.stringify(out));
    await browser.close();
    return;
  }

  const shots = [];
  for (const act of acts) {
    const got = await page.evaluate(async (a) => {
      const K = window.AvatarKit;
      const buddy = document.getElementById('nm-buddy');
      K.nameMarkBuddyAct(a, 60000);
      await new Promise((r) => setTimeout(r, 850));
      const nmd = buddy.getAnimations({ subtree: true }).filter((x) => x.animationName?.startsWith('nmd-'));
      const ends = nmd.map((x) => { const t = x.effect.getTiming(); return t.delay + t.duration * (t.iterations === Infinity ? 1 : t.iterations); });
      return { end: Math.max(3000, ...ends), acting: buddy.classList.contains(`nmb-act-${a}`), shown: buddy.querySelectorAll(`.nmd-${a}`).length };
    }, act);
    if (!got.acting || !got.shown) fails.push(`${act}: acting ${got.acting}, props ${got.shown}`);
    const row = { act, tiles: [] };
    for (const frac of [0.22, 0.5, 0.78]) {
      const clip = await page.evaluate((t) => {
        const buddy = document.getElementById('nm-buddy');
        for (const x of buddy.getAnimations({ subtree: true })) {
          if (!x.animationName) continue;
          x.pause();
          x.currentTime = t;
        }
        const r = buddy.querySelector('.name-mark').getBoundingClientRect();
        return { x: r.x - 40, y: r.y - 34, width: r.width + 80, height: r.height + 62 };
      }, Math.round(got.end * frac));
      row.tiles.push((await page.screenshot({ clip })).toString('base64'));
    }
    shots.push(row);
    await page.evaluate(() => window.AvatarKit.nameMarkBuddyAct(''));
    await page.waitForTimeout(150);
  }
  await page.waitForTimeout(2500);
  const left = await page.evaluate(() => [...document.querySelectorAll('#nm-buddy .nmd')].filter((el) => Number(getComputedStyle(el).opacity) > 0.02).map((el) => el.className));
  if (left.length) fails.push(`left behind: ${left.join(', ')}`);

  const refused = await page.evaluate(() => window.__refused);
  if (refused.length) fails.push(`refused by the page's policy: ${refused[0]}`);

  const sheet = await ctx.newPage();
  await sheet.setViewportSize({ width: 1200, height: 100 });
  const bg = THEME === 'dark' ? '#15161c;color:#ddd' : '#fff;color:#222';
  for (let i = 0; i < shots.length; i += PER) {
    const cells = shots.slice(i, i + PER).map((r) => `<figure>${r.tiles.map((t) => `<img src="data:image/png;base64,${t}">`).join('')}<figcaption>${r.act}</figcaption></figure>`).join('');
    await sheet.setContent(`<body style="margin:0;background:${bg};display:grid;grid-template-columns:repeat(3,400px);font:12px sans-serif"><style>figure{margin:0;display:flex;flex-wrap:wrap;align-content:flex-start;align-items:flex-start;border:1px solid #8884}img{width:132px}figcaption{width:100%}</style>${cells}`);
    const file = `${OUT}/doings-${TAG}-${Math.floor(i / PER) + 1}.png`;
    await sheet.screenshot({ path: file, fullPage: true, scale: 'device' });
    console.log(file);
  }
  console.log(fails.length ? `FAIL\n  ${fails.join('\n  ')}` : `${acts.length} doings shown, nothing left behind`);
  await browser.close();
  process.exit(fails.length ? 1 : 0);
})();
