// The pre-installed Playwright first; CI's e2e job has only `@playwright/test` (boottime step, test_boottime_ci.py).
//: ENGINE=firefox or webkit runs a sweep in that engine (installed apart: PLAYWRIGHT_BROWSERS_PATH).
let engines;
try { engines = require('playwright'); }
catch (e) { engines = require('@playwright/test'); }
const ENGINE = process.env.ENGINE || 'chromium';
const engine = engines[ENGINE];
// The two questions a fresh data dir asks after unlock, answered the moment they
// are drawn, on every document the context loads (an init script, so it is there
// before the app is). `boot` calls it; a sweep that makes its own context calls
// it before its first page.
//
// **Updates ask once** (the owner, 2026-10-05): a fresh data dir is asked
// "Check for updates automatically?" after unlock, a notice that would move
// the page under a sweep's measurements. It is answered "Don't check" here
// (nothing touches the network either way); UPDATE_ASK=1 leaves it for a sweep
// that measures the notice itself.
//
// **By watching for the card, not by waiting for it** (L-general-20). The
// card comes behind the first-run queue, and when is not a number a sweep can
// know: 6 s on one fresh dir, and past 60 s on another, where it then arrived
// seconds after the first tab press, over that sweep's next click. A wait of
// any length either costs a minute on every boot or gives up too soon; an
// observer answers it the moment it is drawn, on every document a sweep loads
// or reloads (an init script, so it is there before the app is).
//: **The sweeps here measure the old look's boxes and press its bars**, which is still one switch away, so a run asks for it;
//: DESIGN=blend is the app's own look, and stable.txt runs those that hold in both. Only where nothing is chosen: a sweep
//: that presses the switch, or sets its own, keeps it through a reload.
const pinDesign = (ctx) => ctx.addInitScript((design) => {
  try { if (!localStorage.getItem('design')) localStorage.setItem('design', design); } catch (e) {}
}, process.env.DESIGN || 'now');

async function quietFirstRun(ctx) {
  await pinDesign(ctx);
  if (!process.env.UPDATE_ASK) {
    await ctx.addInitScript(() => {
      const answer = () => {
        const card = document.getElementById('update-ask');
        const no = card && [...card.querySelectorAll('button')].find((b) => /Don.t check/.test(b.textContent));
        if (no) no.click();
      };
      new MutationObserver(answer).observe(document, { childList: true, subtree: true });
    });
  }
  //: The recovery-key dialog too (RECOVERY_ASK=1 keeps it): it queues behind the
  //: first-run turns like the update question, and one that opened after boot's
  //: one look sat over graphphone's whole run on a fresh dir.
  if (!process.env.RECOVERY_ASK) {
    await ctx.addInitScript(() => {
      const close = () => { const d = document.getElementById('recovery-key-dialog'); if (d && d.open) d.close(); };
      new MutationObserver(close).observe(document, { childList: true, subtree: true, attributes: true, attributeFilter: ['open'] });
    });
  }
}

const OUT = (process.env.SCRATCH||'.') + '/shots';
require('fs').mkdirSync(OUT,{recursive:true});
const PW = 'testpassword123';
const BASE = process.env.BASE || 'http://127.0.0.1:8781';
// Harness trap: a vm.createContext sandbox given Math, Float32Array and the other builtins
// routes every global read through an interceptor, so a worker run that way is 2 to 3 times
// slower than in a browser. Time workers with vm.runInThisContext instead.
// Synthetic PointerEvents dispatched from page.evaluate never reach d3's drag behaviour (a
// profile measured 0 ms per event). Use page.mouse.down, move and up, which are trusted events.
// The browser-context options a sweep may ask for, beyond the viewport.
//
// This list is why INBOX 284 existed: `boot` used to pass `opts.viewport` and
// nothing else, so a sweep that wrote `boot({viewport:{width:390...},
// hasTouch:true, isMobile:true})` got a *desktop* context at a phone's width
// and measured every `(pointer: coarse)` and `(hover: none)` rule on the wrong
// side of its own media query, silently. Two sweeps built their own context to
// get around it (graphtouch.js, then graphphone.js and wbphone.js) rather than
// fix it here. Passing them through is the fix; naming them in one list is so
// the next option a sweep needs is added once, here, rather than worked around
// a fourth time.
//
// `isMobile` also turns on Chromium's mobile viewport and a mobile user agent,
// which is what makes `(pointer: coarse)` match; `hasTouch` alone gives the
// touch API without the media query, so the two are asked for together
// everywhere in this directory.
// `serviceWorkers: "block"` (OPEN 1108): `context.route` does not see what
// the app's service worker serves after the first load, so a sweep that
// overrides a CSS or JS file passes it or its override silently does nothing.
const CTX_OPTS = ['hasTouch', 'isMobile', 'deviceScaleFactor', 'locale',
  'timezoneId', 'colorScheme', 'reducedMotion', 'forcedColors', 'userAgent', 'permissions',
  'serviceWorkers'];
//: An Etc zone where the hour now is about 13:00 (Etc/GMT-N is UTC+N; they run -14 to +12).
function daytimeZone(now = new Date()) {
  let off = 13 - now.getUTCHours();
  if (off > 12) off -= 24;
  if (off < -11) off += 24;
  return off === 0 ? 'Etc/UTC' : `Etc/GMT${off > 0 ? '-' : '+'}${Math.abs(off)}`;
}
//: Fill the lock and submit. The first-run setup asks for the password twice
//: (L-general-137), so the confirm box is filled whenever it shows; every sweep
//: logs in through this (L-general-140).
async function fillLock(page, pw = PW) {
  await page.fill('#lock-password', pw);
  if (await page.isVisible('#lock-password-confirm').catch(() => false)) await page.fill('#lock-password-confirm', pw);
  await page.click('#lock-submit');
}

//: **An override is served or the sweep fails** (L-general-5402). A lazy file comes inside `/bundle.js?f=a.js,b.js`, and
//: the app's service worker answers what a route does not see, so an override by the file's own address alone was never
//: served and a "before" was measured on the "after". The bundle is put together here with the override in its place
//: (joined as routes_bundle.py joins it), `boot` blocks the worker while one is set, a name the app does not have throws
//: at boot, and one that no page asked for by the end is said and fails the run.
async function serveOverrides(ctx, spec) {
  const files = new Map((spec || '').split(',').filter(Boolean).map((pair) => {
    const [name, file] = pair.split('=');
    return [name, require('fs').readFileSync(file, 'utf8')];
  }));
  if (!files.size) return;
  const waiting = new Set(files.keys());
  const text = async (name) => {
    const got = await ctx.request.get(`${BASE}/js/${name}`);
    if (!got.ok()) throw new Error(`OVERRIDE_JS: the app has no /js/${name} (${got.status()})`);
    return got.text();
  };
  for (const name of files.keys()) await text(name);
  const mine = (name) => (waiting.delete(name), files.get(name));
  const serve = (route, body) => route.fulfill({ body, contentType: 'application/javascript' });
  await ctx.route((url) => files.has(url.pathname.replace(/^\/js\//, '')),
    (route) => serve(route, mine(new URL(route.request().url()).pathname.slice(4))));
  const named = (url) => (url.searchParams.get('f') || '').split(',');
  await ctx.route((url) => url.pathname === '/bundle.js' && named(url).some((name) => files.has(name)), async (route) => {
    const parts = named(new URL(route.request().url())).map((name) => (files.has(name) ? mine(name) : text(name)));
    return serve(route, (await Promise.all(parts)).join('\n;\n'));
  });
  process.on('exit', () => {
    if (!waiting.size) return;
    console.log(`OVERRIDE NOT SERVED: ${[...waiting].join(', ')} (no page asked for it, so this run measured the app's own)`);
    process.exitCode = process.exitCode || 3;
  });
}

async function boot(opts={}) {
  //: SCROLLBARS=1 draws real scrollbars, as Windows does (17px, taking
  //: layout width). Headless Chromium hides them by default, which is the
  //: one difference between a sweep and the owner's desktop window that no
  //: viewport or scale setting reproduces (INBOX 397).
  //: `opts.buddy` picks the companion after boot (see the end of this function).
  //: `opts.args` are extra Chromium flags (the captions sweep's fake
  //: microphone: --use-fake-device-for-media-stream and a WAV to play).
  const browser = await engine.launch({
    ...(process.env.HEADED ? { headless: false } : {}),
    ...(process.env.SCROLLBARS ? { ignoreDefaultArgs: ["--hide-scrollbars"] } : {}),
    ...(opts.args ? { args: opts.args } : {}),
  });
  const ctxOpts = {viewport: opts.viewport||{width:1440,height:900}, deviceScaleFactor: opts.scale || 1};
  for (const k of CTX_OPTS) if (opts[k] !== undefined) ctxOpts[k] = opts[k];
  //: A route does not see what the worker answers, so an override needs it out of the way.
  if (process.env.OVERRIDE_JS || process.env.OVERRIDE_CSS) ctxOpts.serviceWorkers = 'block';
  //: `daytime: true` puts the page's clock in the early afternoon, whatever the real hour: the
  //: companion yawns at night (22:00 to 06:00) in place of a drift or a pick, so a sweep run at
  //: night failed on a fresh data dir (2026-11-22, companionlife "drift: no change" at 05:53Z).
  if (opts.daytime && opts.timezoneId === undefined) ctxOpts.timezoneId = daytimeZone();
  if (ENGINE === 'firefox') delete ctxOpts.isMobile; // Firefox has no mobile viewport and throws on it.
  const ctx = await browser.newContext(ctxOpts);
  // Deterministic theme: the app remembers the last theme server-side, so a
  // sweep after a dark screenshot run would otherwise measure dark. THEME=dark
  // to sweep the other one.
  // The welcome tour is a race, not a step. Every context is a fresh profile,
  // so `maybeShowOnboarding` opens it after unlock, sometimes *after* the
  // hide below has already run, and then every click times out on
  // "#onboarding-overlay intercepts pointer events" (it cost two sweep runs).
  // Marking it done before the app boots is the only ordering that cannot
  // lose; the hide below stays as the belt to this braces.
  // `tourDone` for the same reason, and it is the same race one step along:
  // an install that has already seen the welcome is offered the guided tour
  // once, in a toast with a "Take the tour" button (maybeShowOnboarding in
  // app.js). A sweep that let that offer appear would measure a toast nobody
  // asked about, and a click landing on it. A sweep that wants the tour opens
  // it itself (scratchpad/ui-sweeps/tour.js does).
  // LOOK picks a look by its preset id (`default` is Classic), for a sweep
  // that has to hold in more than the default look. Unset means whatever the
  // app's own default is, which is what every older sweep measured.
  //: CPU=<rate> marks the lag log's rows as throttled (lag-watch.js reads `window.lagThrottled`), so
  //: a sweep that slows the CPU is not read as a real lag day (audit 1031 PF9).
  await ctx.addInitScript((rate) => { if (rate) window.lagThrottled = rate; }, Number(process.env.CPU) || 0);
  await ctx.addInitScript((look) => {
    try {
      if (look) localStorage.setItem('themePreset', look);
    } catch (e) {}
  }, process.env.LOOK || '');
  // LOOK= must not leak into the data dir (ledger 1541): the app mirrors the
  // look to the server's preferences, so a later sweep on the same dir would
  // inherit it. The preset stays in this context's localStorage (set above);
  // the write that would carry it to the server loses the key.
  if (process.env.LOOK) {
    await ctx.route((url) => /\/preferences$/.test(url.pathname), async (route) => {
      const req = route.request();
      if (req.method() !== 'PUT') return route.continue();
      try {
        const body = JSON.parse(req.postData() || '{}');
        const strip = (o) => { if (o && typeof o === 'object') { delete o.themePreset; for (const k of Object.keys(o)) strip(o[k]); } };
        strip(body);
        return route.continue({ postData: JSON.stringify(body) });
      } catch (e) { return route.continue(); }
    });
  }
  // GLASS=off (or on) sets the glass preference over whatever the look says,
  // for a sweep that has to hold with the glass-off list applied.
  await ctx.addInitScript((glass) => {
    try {
      if (glass) localStorage.setItem('glass', glass);
    } catch (e) {}
  }, process.env.GLASS || '');
  // FONT=mono (or any `#font-seg` value) sweeps that Appearance font, so
  // touch.js, docks.js and every sweep on this boot can run the font matrix
  // (fontmatrix.js) the way errors.js does.
  // `timerFns: true` keeps the companion's private timer callbacks (avatars.js is one closure, so nameMarkBuddyTick and
  // nameMarkBuddyBeat are not globals) in `window.__timerFns`, for a sweep that forces a tick or a beat now. Only
  // named callbacks of those two, passed on to the real setTimeout unchanged.
  if (opts.timerFns) {
    await ctx.addInitScript(() => {
      const real = window.setTimeout;
      window.__timerFns = {};
      window.setTimeout = function (fn, ...rest) {
        if (typeof fn === 'function' && /^nameMarkBuddy(Tick|Beat)$/.test(fn.name)) window.__timerFns[fn.name] = fn;
        return real.call(this, fn, ...rest);
      };
    });
  }
  await ctx.addInitScript((font) => {
    try {
      if (font) localStorage.setItem('font', font);
    } catch (e) {}
  }, process.env.FONT || '');
  await ctx.addInitScript((t) => {
    try {
      localStorage.setItem('theme', t);
      localStorage.setItem('onboardingDone', '1');
      localStorage.setItem('tourDone', '1');
      // The companion's one-time nudge is a toast too (avatars.js,
      // `nameMarkBuddyHint`): marked seen for the same reason. A sweep that
      // wants it clears this key.
      if (!localStorage.getItem('nm-buddy-hint-sweep')) localStorage.setItem('nm-buddy-hint', 'done');
    } catch (e) {}
  }, process.env.THEME || 'light');
  // OVERRIDE_JS="whiteboard.js=/tmp/base/whiteboard.js" serves that file in
  // place of the app's own, so a "before" can be measured against a base
  // commit's script on the same server and data dir as the "after".
  // Several at once, comma separated: "a.js=/p/a.js,b.js=/p/b.js".
  await serveOverrides(ctx, process.env.OVERRIDE_JS);
  // The same for one stylesheet: OVERRIDE_CSS="07-whiteboard-misc.css=/path".
  if (process.env.OVERRIDE_CSS) {
    const [name, file] = process.env.OVERRIDE_CSS.split('=');
    const body = require('fs').readFileSync(file, 'utf8');
    await ctx.route(`**/css/${name}*`, (route) => route.fulfill({ body, contentType: 'text/css' }));
  }
  await quietFirstRun(ctx);
  const page = await ctx.newPage();
  //: SLOW=1 (a loaded machine, load past 30): every wait and the boot get
  //: four times as long, so a sweep measures rather than times out.
  if (process.env.SLOW) page.setDefaultTimeout(120000);
  page.on('pageerror', e=>console.log('PAGEERROR:', e.message, '\n', (e.stack||'').split('\n').slice(0,6).join('\n')));
  page.on('console', m=>{ if(m.type()==='error') console.log('CONSOLE-ERR:', m.text().slice(0,160)); });
  //: `clock`: the page's clock starts there and runs on (quickadd.js's phrase
  //: set is written for one "now").
  if (opts.clock) await page.clock.install({ time: new Date(opts.clock) });
  //: PW_TIMEOUT=120000 on a machine so loaded that a page takes over 30 s to
  //: answer (load average 40+): every wait in the sweep gets the longer limit.
  if (process.env.PW_TIMEOUT) page.setDefaultTimeout(Number(process.env.PW_TIMEOUT));
  await page.goto(BASE + '/', {waitUntil:'domcontentloaded', timeout: Number(process.env.PW_TIMEOUT) || 30000});
  //: **Two ways in** (OPEN.md, 0.3.3): a notebook with "Ask for a password
  //: when the app opens" turned off never shows `#lock-password` on this
  //: computer, and waiting for it timed out every sweep on such a data dir.
  //: So wait for whichever comes first: the lock field, or the app itself
  //: (the boot splash down, the lock overlay hidden, a token stored).
  const way = await (await page.waitForFunction(() => {
    const field = document.getElementById('lock-password');
    const overlay = document.getElementById('lock-overlay');
    const splash = document.getElementById('boot-splash');
    if (field && overlay && !overlay.classList.contains('hidden') && field.offsetParent !== null) return 'lock';
    const settled = !splash || splash.classList.contains('hidden');
    if (settled && overlay && overlay.classList.contains('hidden') && localStorage.getItem('token')) return 'app';
    return false;
  }, null, {timeout:Number(process.env.BOOT_MS||(process.env.SLOW?90000:20000)), polling:100})).jsonValue();
  if (way === 'lock') {
    await fillLock(page);
  }
  //: Was a fixed 3 s on every boot; the app is ready when the lock is down, the splash is gone and the
  //: preferences have arrived (what the waits below and every sweep's first step read).
  await page.waitForFunction(() => {
    const overlay = document.getElementById('lock-overlay');
    const splash = document.getElementById('boot-splash');
    return (!overlay || overlay.classList.contains('hidden')) && (!splash || splash.classList.contains('hidden'))
      && typeof prefsCache !== 'undefined' && !!prefsCache;
  }, null, { timeout: Number(process.env.BOOT_MS || (process.env.SLOW ? 90000 : 20000)), polling: 100 }).catch(() => {});
  await page.waitForTimeout(300);
  //: **The opening curtain** (INBOX 577): after a good password the lock
  //: screen stays up, its button saying "Opening…", while the first tab
  //: draws (`curtainShell`), and fades once it has. Waited out here, or a
  //: loaded machine's slow first tab read as a failed unlock and the field
  //: was filled again as it faded.
  await page.waitForFunction(() => !document.documentElement.classList.contains('shell-curtain')
    && !document.querySelector('#lock-overlay.lock-leaving'), null, { timeout: 15000, polling: 100 }).catch(() => {});
  //: On a loaded machine the unlock answer lands after the fixed waits above, and the
  //: field is still on screen (disabled, "Opening…"). Refilling it then waits on a
  //: disabled input until the timeout. Give the first unlock the time it needs.
  if (way === 'lock') await page.waitForFunction(() => document.getElementById('lock-overlay')?.classList.contains('hidden'), null, { timeout: Number(process.env.BOOT_MS||20000), polling: 200 }).catch(() => {});
  if (way === 'lock' && await page.$('#lock-password') && await page.isVisible('#lock-password')) {
    await fillLock(page, PW); await page.waitForTimeout(3000);
  }
  //: **The server preference wins over localStorage** (UX audit, 2026-10-18):
  //: THEME=dark wrote the key before load, but the saved theme then won, so
  //: every "dark" sweep measured light. Set it through the app's own
  //: choice function once unlocked, and the data-theme is checked.
  {
    const want = process.env.THEME || 'light';
    //: **Through the app's own quiet window** (CI toursteps and deepflows, 2026-12-06): a theme the sweep corrects is
    //: a look change like any other, and settings history raises "Theme: dark to light" with an Undo for 10 s,
    //: at the bottom of a 390 window over Save, so `createNote`'s click timed out behind it. `settingsLook.quiet` is
    //: the window the Appearance buttons use to keep their own toast; the correction is not a person's act.
    await page.evaluate((t) => {
      if (document.documentElement.dataset.theme === t || typeof applyThemeChoice !== 'function') return;
      if (typeof settingsLook !== 'undefined') settingsLook.quiet = Date.now() + 5000;
      applyThemeChoice(t);
    }, want).catch(() => {});
    await page.waitForTimeout(400);
    const got = await page.evaluate(() => document.documentElement.dataset.theme).catch(() => '');
    if (got !== want) console.log('BOOT-WARN: data-theme is', JSON.stringify(got), 'not', want);
  }
  //: **The font too** (2026-11-22, CI shard 3): fontmatrix saves each font it sweeps to the server, so every
  //: later sweep in a shared data dir ran in the last one ("readable"), and companionsmooth's card perch and the
  //: graph popup at 390 failed only after it. FONT=<name> is set the same way; without it the font is the default.
  await page.evaluate((f) => {
    if (typeof prefs === 'undefined' || typeof applyAppearance !== 'function') return;
    const now = prefs.get('font', '');
    if (f ? now === f : !now) return;
    if (typeof settingsLook !== 'undefined') settingsLook.quiet = Date.now() + 5000;
    if (f) prefs.set('font', f); else prefs.remove('font');
    applyAppearance();
  }, process.env.FONT || '').catch(() => {});
  await page.evaluate(()=>{ const o=document.getElementById('onboarding-overlay'); if(o) o.classList.add('hidden'); });
  //: **Settings' listeners load on its first open** (the `settingsControls` bundle), so a sweep
  //: that sets a Settings control and fires its `change` without opening Settings changed
  //: nothing: 39 companion sweeps found no `#nm-buddy` (L554). Loaded here only for a sweep
  //: whose text drives a Settings control that way, so every other boot stays as it was.
  {
    let text = '';
    try { text = require('fs').readFileSync(require.main.filename, 'utf8'); } catch {}
    if (/\$\('avatar-buddy/.test(text)) await page.evaluate(() => typeof ensureModule === 'function' && ensureModule('settingsControls')).catch(() => {});
  }
  await page.waitForTimeout(800);
  //: **Updates ask once** (the owner, 2026-10-05): a fresh data dir is asked
  //: "Check for updates automatically?" after unlock, a notice that would move
  //: the page under a sweep's measurements. Answered "Don't check" here (nothing
  //: touches the network either way); UPDATE_ASK=1 leaves it for a sweep
  //: that measures the notice itself. Answered through the API first, and the
  //: notice, if it still comes, by `quietFirstRun`'s observer (L-general-20).
  if (!process.env.UPDATE_ASK) {
    await page.waitForFunction(() => typeof prefsCache !== 'undefined' && prefsCache, null, {timeout: 8000}).catch(() => {});
    await page.evaluate(async () => {
      if (typeof prefsCache === 'undefined' || prefsCache?.update_choice_made !== false) return;
      Object.assign(prefsCache, await apiJson('/update/choice', { method: 'POST', body: JSON.stringify({ check: false }) }));
    }).catch(() => {});
  }
  //: **Search by meaning asks once too** (semantic-notice.js): the first save
  //: that wants the missing package raises a sticky toast, which sat over the
  //: bottom controls of whatever a sweep measured (touch: nine "covered"
  //: findings, landing mid-run, so it cannot be dismissed at boot; and it landed
  //: over the tour's Next button, tour.js timed out clicking through it). Answered
  //: "No thanks" up front, with the same preference write the toast makes, so
  //: it is never asked; SEMANTIC_ASK=1 leaves it for a sweep that measures it.
  //: Only while unanswered: a sweep booting on a shared server mid-run of another
  //: wrote false over deepflows settings' switch ("went back to off", 1 in 3 runs).
  if (!process.env.SEMANTIC_ASK) {
    await page.evaluate(async () => {
      const p = await apiJson('/preferences', { silent: true }).catch(() => null);
      if (p && p.semantic_choice_made) return;
      const saved = await apiJson('/preferences', { method: 'PUT', body: JSON.stringify({ semantic_auto_install: false, answered: 'semantic' }) }).catch(() => null);
      if (saved && typeof prefsCache !== 'undefined' && prefsCache) Object.assign(prefsCache, saved);
      document.querySelectorAll('#toast-box .toast-action').forEach((b) => { if (/No thanks/.test(b.textContent)) b.click(); });
    }).catch(() => {});
  }
  //: SWEEP_EAGER=1 loads every lazy module (app.js ensureModule) before the sweep starts, for the
  //: older sweeps written when the Settings, whiteboard and map code was eager (L554).
  if (process.env.SWEEP_EAGER) {
    await page.evaluate(async () => { if (typeof ensureModule === 'function' && typeof LAZY_MODULES === 'object') await Promise.all(Object.keys(LAZY_MODULES).map((k) => ensureModule(k))); }).catch(() => {});
    await page.waitForTimeout(500);
  }
  //: `buddy` ('atlas', 'me', 'off' ...): the companion chosen through Settings and waited for in the
  //: page, at any width (L-ui-modernisation-250: the 4x lag probes below 1280 drew no Atlas).
  if (opts.buddy) {
    await setBuddy(page, opts.buddy);
    if (opts.buddy !== 'off') await page.waitForSelector('#nm-buddy', { state: 'attached', timeout: 10000 });
  }
  //: `signIn` says which way it came in: 'lock' or 'app' (sign-in off).
  return {browser, ctx, page, OUT, signIn: way};
}
// Open the Library on its Boards & maps sub-tab and wait until the board code
// has arrived, for a sweep that is about a board (OPEN.md: "board sweeps that
// only click the Library tab time out").
//
// Two traps, both measured. The Library reopens on the sub-tab it was last
// left on (it is mirrored to the server, so a fresh browser context inherits
// whatever another sweep left), so a sweep that only presses the Library tab
// can land on Files or Images and wait for a board that never loads. And the
// board code is a lazy bundle that the Boards sub-tab fetches: a fixed sleep
// after the press is a guess at how long that takes on a loaded machine, so it
// waits for the functions instead. The press is repeated inside the wait, since
// switching to the Library restores the last sub-tab a moment *after* the
// switch and can undo a press made too early (`skeletons.js` found that).
//
// `fns` are the functions to wait for: `initWhiteboard` and `wbOpenSidebar` are
// defined only by the bundle (a stand-in answers to `openWhiteboardBoard` and a
// few more from the start, so those say nothing about whether it has loaded).
async function openBoardsTab(page, fns = ['initWhiteboard', 'wbOpenSidebar'], timeout = 20000) {
  await page.evaluate(() => switchTab('library'));
  await page.waitForFunction(({ names }) => {
    const button = document.querySelector('#library-subtabs [data-target="library-view-whiteboard"]');
    if (!button) return false;
    if (!button.classList.contains('active')) { button.click(); return false; }
    return names.every((f) => typeof window[f] === 'function');
  }, { names: fns }, { timeout, polling: 100 });
  // The bundle's files run one after another: `initWhiteboard` is there before
  // the later files (`wbFmtState` in whiteboard-format.js), so wait for all of it.
  await page.evaluate(() => ensureModule('boards'));
}

// After `openWhiteboardBoard(id)` has been called: wait until the board is on
// screen (its top bar and its canvas laid out) and its first render has put
// its objects on the page, instead of a sleep sized for an idle machine.
// `objects` is how many `.wb-object` the board is known to hold (0 for an empty
// one, which has nothing to wait for).
async function waitForBoardOpen(page, objects = 0, timeout = 20000) {
  await page.waitForFunction((n) => {
    const bar = document.getElementById('wb-topbar');
    const box = document.getElementById('whiteboard-container');
    if (!bar || !bar.offsetParent || !box || !box.offsetParent) return false;
    return document.querySelectorAll('#whiteboard-container .wb-object').length >= n;
  }, objects, { timeout, polling: 100 });
  // One frame for the render's own follow-ups (the fit, the guides).
  await page.evaluate(() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r))));
}

// BEFORE_DIR (a sweep's before and after): a directory of older copies of
// frontend js and css files, by their own names (atlas-life.js,
// 08-consistency.css...), served in place of the current ones; the page is
// reloaded and unlocked under them. Returns whether it routed anything.
async function routeBefore(ctx, page, dir = process.env.BEFORE_DIR) {
  if (!dir) return false;
  const fs = require('fs');
  for (const name of fs.readdirSync(dir)) {
    const kind = name.endsWith('.css') ? 'css' : name.endsWith('.js') ? 'js' : '';
    if (!kind) continue;
    const re = new RegExp(`/${kind}/${name.replace(/[.]/g, '\\.')}(\\?|$)`);
    await ctx.route(re, (r) => r.fulfill({ path: `${dir}/${name}`, contentType: kind === 'css' ? 'text/css' : 'text/javascript' }));
  }
  await page.reload({ waitUntil: 'domcontentloaded' });
  await page.waitForTimeout(800);
  if (await page.isVisible('#lock-password')) { await fillLock(page, PW); }
  await page.waitForTimeout(2500);
  return true;
}

// Main-thread CPU in ms, read from the kernel's per-thread on-CPU time for the renderers'
// main threads (/proc/<pid>/task/<tid>/schedstat, first field, ns). Unlike
// Performance.getMetrics TaskDuration (wall time inside tasks) it does not count the time a
// busy shared machine keeps the thread off a core, so a budget set on it holds on a loaded
// runner. Pass the browser from `boot`; take a before and an after and subtract.
async function mainCpuMs(browser) {
  const fs = require('fs');
  const s = await browser.newBrowserCDPSession();
  const { processInfo } = await s.send('SystemInfo.getProcessInfo');
  await s.detach();
  let ns = 0;
  // A renderer's main thread is the one whose tid is the process id.
  for (const p of processInfo.filter((x) => x.type === 'renderer')) {
    try { ns += Number(fs.readFileSync(`/proc/${p.id}/task/${p.id}/schedstat`, 'utf8').split(' ')[0]); } catch (e) { /* process ended */ }
  }
  return ns / 1e6;
}

// The full figure, on every machine (L-ui-modernisation-201): the frame budget's lite set
// (`data-atlas-lite`, atlas-life.js) engages when frames run slow, so a loaded runner would
// measure half a figure and a quiet one the whole. Refusing the attribute pins the measure to
// the figure the owner sees on a mains-powered desktop.
async function pinFullFigure(page) {
  await page.evaluate(() => {
    const root = document.documentElement, set = root.setAttribute.bind(root);
    root.removeAttribute("data-atlas-lite");
    root.setAttribute = (k, v) => (k === "data-atlas-lite" ? undefined : set(k, v));
  });
}

// A fresh library holds nothing to measure, so a sweep about the Library's readings seeds
// it itself: the uploads through seed-libtext.js, then the readings (a caption, a vision
// reading, fourteen page reads a file) straight into the database with seed-libtext.py,
// which needs the data dir (DATA, or TESSELLATE_DATA_DIR when that is what served it).
// Only when the library is empty, so a second run on the same dir adds nothing.
async function seedLibtextIfEmpty(page) {
  const path = require('path');
  const { execFileSync } = require('child_process');
  //: Seeded once its own files are there, not merely any file: in CI the
  //: sweeps of one job share a data dir, and an earlier sweep's upload left
  //: the library non-empty with no reading, so uitrio's Files box was missing.
  const rows = await page.evaluate(async () => {
    const r = await apiJson('/media');
    const items = Array.isArray(r) ? r : r.items || r.media || r.files || [];
    return items.filter((m) => /rates-handbook\.pdf|price-board\.png/.test(JSON.stringify(m))).length;
  });
  if (rows) return false;
  const DATA = process.env.DATA || process.env.TESSELLATE_DATA_DIR;
  if (!DATA) throw new Error('empty library and no DATA (the data dir) to seed the readings into');
  execFileSync('node', [path.join(__dirname, 'seed-libtext.js')], {stdio: 'inherit', env: process.env});
  execFileSync(venvPython(), [path.join(__dirname, 'seed-libtext.py'), path.join(DATA, 'tessellate.db')], {stdio: 'inherit'});
  return true;
}

//: The python a sweep runs its seeds with: VENV (the python prefix CI passes
//: ci_sweeps.sh, as serve.sh reads it), else the repo's .venv, else python3.
//: CI has no .venv (asktab, libreadingfoot: spawn ENOENT).
function venvPython() {
  const fs = require('fs');
  const path = require('path');
  if (process.env.VENV) return path.join(process.env.VENV, 'bin', 'python');
  const local = path.resolve(__dirname, '..', '..', '.venv', 'bin', 'python');
  return fs.existsSync(local) ? local : 'python3';
}

//: A sweep about long lists seeds its own thousand notes (seed-timeline-bulk.py)
//: once per data dir, a marker file saying so: in CI the job's sweeps share one
//: dir and libtlscroll found 15 rows and no scroller. Without DATA it measures
//: whatever the served notebook holds, as before.
function seedBulkOnce(count) {
  const fs = require('fs');
  const path = require('path');
  const { execFileSync } = require('child_process');
  const DATA = process.env.DATA || process.env.TESSELLATE_DATA_DIR;
  if (!DATA) return false;
  const mark = path.join(DATA, '.seeded-bulk');
  if (fs.existsSync(mark)) return false;
  execFileSync(venvPython(), [path.join(__dirname, 'seed-timeline-bulk.py'), path.join(DATA, 'tessellate.db'), String(count)], {stdio: 'inherit'});
  fs.writeFileSync(mark, String(count));
  return true;
}

// The Settings pane is built when it is first opened, so `#avatar-buddy` does not exist after boot: open it, choose the companion
// the way its own control does, close it. `kind` is a value of that select (me, atlas, off ...).
async function setBuddy(page, kind) {
  if (!(await page.$('#avatar-buddy'))) {
    // Through the button's own handler, not a click: below 600 the phone shell hides #settings-btn
    // and the click timed out, so a 4x probe at 390 or 800 ran without Atlas (L-ui-modernisation-250).
    await page.evaluate(() => openSettingsModal());
    await page.waitForSelector('#avatar-buddy', { state: 'attached', timeout: 10000 });
  }
  // The control is in the page before its change listener (the lazy settingsControls bundle): on a loaded CI runner the
  // bundle took longer than the ten seconds of retries and the pick fell on nothing, silently (companionfade, shard 4 on
  // 6a9894d89: pref null). Wait for the bundle the way the app does, then send the change until the preference holds.
  await page.evaluate(() => (typeof ensureModule === 'function' ? ensureModule('settingsControls') : true));
  let held = false;
  for (let i = 0; i < 20 && !held; i += 1) {
    held = await page.evaluate((k) => { localStorage.removeItem('nm-buddy-spots'); const b = document.getElementById('avatar-buddy'); b.value = k; b.dispatchEvent(new Event('change', { bubbles: true })); return prefs.get('avatar-buddy', null) === k; }, kind);
    if (!held) await page.waitForTimeout(500);
  }
  if (!held) throw new Error(`setBuddy: the pick "${kind}" never held (avatar-buddy is ${await page.evaluate(() => prefs.get('avatar-buddy', null))})`);
  await page.keyboard.press('Escape');
  await page.waitForTimeout(400);
}
// A new board or map by name, the way the app makes one (wbCreateBlankBoard): "New" makes an
// untitled board at once now, and the template dialog the sweeps once filled
// (#wb-template-name, #wb-template-create) is the split menu's, so they fill it no longer.
async function newBoard(page, name, kind = 'board', timeout = 30000) {
  await openBoardsTab(page, ['initWhiteboard', 'createNewBoard', 'wbShowCanvasView']);
  await page.evaluate(([n, k]) => { wbShowCanvasView(); return createNewBoard.sweep.wbCreateBlankBoard(n, k); }, [name, kind === 'map' ? 'map' : 'board']);
  await page.waitForFunction((k) => Boolean(window.currentBoardId) && (k !== 'map' || wbIsMap()), kind, { timeout, polling: 100 });
  await waitForBoardOpen(page, 0, timeout);
}

//: Press the note box a person sees. The live editor mounts over `#entry-content` once its bundle is in, which can be
//: before the press or during it: a click on the textarea then waits 30 s for a box that something else covers.
async function clickNoteBox(page) {
  for (let i = 0; i < 10; i += 1) {
    const live = await page.$('.note-surface:has(#entry-content) .cm-content');
    const done = await (live || page.locator('#entry-content')).click({ timeout: 2000 }).then(() => true, () => false);
    if (done) return;
  }
  throw new Error('the note box could not be pressed');
}

//: The stand-in answering model (scratchpad/fake_answer_server.py) a grounding sweep asks: FAKE when the caller
//: serves one, else one started here on BASE's port + 3000 (delayMs a token: FAKE_DELAY_MS) and stopped when the
//: sweep exits. The rerun lane serves a fake Ollama only, so askgrounding and chatlivecite had nothing to ask.
let fakeAnswererUrl = '';
async function fakeAnswerer(delayMs = 0) {
  if (process.env.FAKE) return process.env.FAKE;
  if (fakeAnswererUrl) return fakeAnswererUrl;
  const path = require('path');
  const port = Number(new URL(BASE).port || 80) + 3000;
  const child = require('child_process').spawn(venvPython(), [path.join(__dirname, '..', 'fake_answer_server.py'), String(port)], { env: { ...process.env, FAKE_DELAY_MS: String(delayMs) }, stdio: 'ignore' });
  process.on('exit', () => child.kill());
  const url = `http://127.0.0.1:${port}/v1`;
  for (let i = 0; i < 50; i += 1) {
    if (await fetch(`${url}/models`).then((r) => r.ok, () => false)) break;
    await new Promise((r) => setTimeout(r, 200));
  }
  fakeAnswererUrl = url;
  return url;
}

//: Every move the companion makes from here on, into `window.__moves`. Each one sets `nmb.spot`; a wrapper round the page's
//: global `nameMarkBuddyMoveTo` sees none of the app's own (its files hold the function itself), so a sweep that counted
//: moves that way passed on an empty list. `how`: `poof`, `go` (drawn moving there) or `place`.
async function watchMoves(page) {
  await page.evaluate(() => {
    window.__moves = [];
    let spot = nmb.spot;
    let at = [nmb.x, nmb.y].map(Math.round);
    Object.defineProperty(nmb, 'spot', { configurable: true, enumerable: true, get: () => spot, set: (to) => {
      if (to && to !== spot) {
        const move = { t: Math.round(performance.now()), kind: to.kind || '', x: Math.round(to.x), y: Math.round(to.y), was: at, pose: to.pose, how: 'place', from: new Error().stack.split('\n').slice(2, 5).map((l) => l.trim().split(' ')[1]).join('<') };
        window.__moves.push(move);
        at = [move.x, move.y];
        queueMicrotask(() => { move.how = document.getElementById('nm-buddy')?.classList.contains('nmb-poofing') ? 'poof' : nmb.anim?.playState === 'running' ? 'go' : 'place'; move.route = document.getElementById('nm-buddy')?.dataset.route || ''; });
      }
      spot = to;
    } });
  });
}

module.exports = {playwright: engines, boot, serveOverrides, fillLock, clickNoteBox, quietFirstRun, pinDesign, fakeAnswerer, OUT, PW, BASE, openBoardsTab, waitForBoardOpen, routeBefore, setBuddy, newBoard, seedLibtextIfEmpty, seedBulkOnce, venvPython, mainCpuMs, pinFullFigure, watchMoves };
