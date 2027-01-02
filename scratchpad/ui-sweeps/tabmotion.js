// Every tab and sub-tab press, cold and back again: what moves once the page can be seen, frames with nothing or half of
// it, how long the press takes, and who forces layout in it (L-ui-modernisation-6601, L-general-6450, 6452, 6453).
//   BASE=http://127.0.0.1:8811 node scratchpad/ui-sweeps/tabmotion.js
// W=1920,1440,390  CPU=1,4  SIDE=open,folded  GROUPS=tabs,notes,library,settings  ONLY=graph,ask
// VISITS=cold,back,warm (first presses of a new browser; the same again; the app opened a second time)
// MODE=move samples every box each frame (after the frame, so nothing is forced in it); MODE=time leaves the page alone and
// reads long tasks and long animation frames; TRACE=1 adds each forced style and layout by its caller (file:line:function).
// SCROLLBARS=1 draws real ones; REDUCED=1; PLAIN=1 leaves glass and the background off. JSON=<file>. VERBOSE=1.
//   moved   boxes in view that end elsewhere, or went and came back (the page's own slide is taken off); jump: the furthest, px
//   chrome  the same for the top bar, the status bar, the docks and strips and the page's scrollbar
//   blank   frames with no page; half: frames with under half of what the page has at the end, outline and page being left aside
//   page    ms from the press to the page's own first frame;  task: the longest;  forced: ms of forced layout in long frames
const { boot } = require('./lib.js');
const list = (k, d) => (process.env[k] || d).split(',').filter(Boolean);
const MODES = list('MODE', 'move,time'), ONLY = list('ONLY', ''), VISITS = list('VISITS', 'cold,back');
const GROUPS = {
  tabs: { bar: '#tab-bar', page: (n) => `#tab-${n}`, names: ['notes', 'library', 'chat', 'graph', 'timeline', 'reminders', 'dashboard'], button: (n) => `#tab-btn-${n}` },
  notes: { open: 'notes', page: (n) => `#${n}`, names: ['ask', 'capture', 'writing-room', 'questions', 'goals', 'tasks', 'promises', 'browse'], button: (n) => `#notes-subtabs [data-section="${n}"]` },
  library: { open: 'library', page: (n) => `#${{ all: 'library-view-documents', docs: 'library-view-docs', boards: 'library-view-whiteboard', images: 'library-view-media', files: 'library-view-media' }[n] || `library-view-${n}`}`,
    names: ['docs', 'boards', 'images', 'files', 'recordings', 'skills', 'links', 'contacts', 'contents', 'all'], button: (n) => `#library-subtab-${n}` },
  settings: { open: 'settings', page: (n) => `#settings-${n}`, names: ['appearance', 'models', 'skills', 'tools', 'extras', 'data', 'about', 'general'], button: (n) => `#settings-nav button[data-section="${n}"]` },
};

function recorder() {
  const R = (window.__tm = { long: [], loaf: [], shifts: [] });
  const add = (type, fn) => { try { new PerformanceObserver((l) => l.getEntries().forEach(fn)).observe({ type, buffered: true }); } catch (e) {} };
  const name = (n) => { n = n?.nodeType === 3 ? n.parentElement : n; if (!n) return '?'; const me = n.id ? `#${n.id}` : `${n.nodeName.toLowerCase()}${typeof n.className === 'string' && n.className ? '.' + n.className.trim().split(/\s+/).slice(0, 2).join('.') : ''}`; const up = !n.id && n.parentElement?.closest('[id]'); return up ? `#${up.id} ${me}` : me; };
  add('longtask', (e) => R.long.push([e.startTime, e.duration]));
  add('long-animation-frame', (e) => R.loaf.push({ t: e.startTime, d: e.duration, s: e.scripts.map((s) => ({ d: Math.round(s.duration), f: Math.round(s.forcedStyleAndLayoutDuration), at: `${s.sourceURL.split('/').pop().split('?')[0]}:${s.sourceFunctionName || s.invoker}` })) }));
  const ASIDE = '#nm-buddy, #toast-box, .page-staying, .art-holder, canvas, .tab-placeholder, .skeleton, #dash-clock, #dash-hero-emblem, svg *, [class^="emblem-"]';
  add('layout-shift', (e) => R.shifts.push({ t: e.startTime, v: e.value, on: e.sources.filter((s) => !(s.node?.nodeType === 1 ? s.node : s.node?.parentElement)?.closest(ASIDE)).map((s) => `${name(s.node)} ${Math.round(s.previousRect.x)},${Math.round(s.previousRect.y)},${Math.round(s.previousRect.width)}x${Math.round(s.previousRect.height)}>${Math.round(s.currentRect.x)},${Math.round(s.currentRect.y)},${Math.round(s.currentRect.width)}x${Math.round(s.currentRect.height)}`) }));
  const CHROME = '#tab-bar, #tab-bar > button, header, #status-bar, .status-bar, .dock, .tabs-line, .tabs-line > button, #settings-nav, .modal-head';
  const opacity = (el) => { let o = 1; for (let n = el; n && n !== document.body; n = n.parentElement) { const s = getComputedStyle(n); o *= +s.opacity; if (s.visibility === 'hidden' || /inset\(100%/.test(s.clipPath)) return 0; } return o; };
  R.sample = (sel, tab) => {
    const run = (R.run = { frames: [], boxes: new Map(), t0: performance.now(), shown: null, before: [...document.querySelectorAll('.tab-page:not(.hidden), .library-view-section:not(.hidden), .settings-section:not(.hidden)')] });
    const chan = new MessageChannel();
    const take = () => {
      if (R.run !== run || performance.now() - run.t0 > R.most) return;
      const t = Math.round(performance.now() - run.t0), page = document.querySelector(sel);
      const outer = page?.closest('.tab-page') || page;
      const outlined = !!outer?.querySelector('.tab-placeholder:not(.tab-placeholder-leaving)');
      //: Images and Files are one section: until the press lands, what is up is the kind before.
      const up = !!page && !!document.querySelector(tab)?.matches('.active, [aria-selected="true"], [aria-current]') && page.getClientRects().length > 0 && !page.closest('.page-arriving, .page-staying') && !outlined && opacity(page) > 0.05;
      const staying = !!document.querySelector('.page-staying') || run.before.some((el) => el !== page && el.getClientRects().length > 0 && !el.closest('.page-arriving')), leaving = !!outer?.querySelector('.tab-placeholder-leaving');
      if (up && run.shown == null) run.shown = t;
      const slide = up ? [page, page.parentElement?.closest('.page-in')].reduce((s, el) => { const v = el && getComputedStyle(el).translate; if (!v || v === 'none') return s; const [x, y = 0] = v.split(' ').map(parseFloat); return [s[0] + x, s[1] + y]; }, [0, 0]) : [0, 0];
      let count = 0;
      const look = (el, chrome) => {
        const r = el.getBoundingClientRect();
        if (r.width < 24 || r.height < 12 || r.bottom < 0 || r.top > innerHeight || r.right < 0 || r.left > innerWidth) return;
        if (el.closest(ASIDE) || !el.checkVisibility({ visibilityProperty: true, opacityProperty: true })) return;
        if (!chrome) count += 1;
        const inPage = page?.contains(el) || (outer?.contains(el) && outer.classList.contains('page-in'));
        //: Only what of it is on screen: a list going from 31,000px to 38,000 below the window has moved nothing anyone sees.
        const cut = (from, size, most) => { const a = Math.max(from, -1), b = Math.min(from + size, most + 1); return [a, b - a]; };
        const [x, width] = cut(r.x - (inPage ? slide[0] : 0), r.width, innerWidth), [y, height] = cut(r.y - (inPage ? slide[1] : 0), r.height, innerHeight);
        const at = [x, y, width, height].map((v) => Math.round(v));
        const had = run.boxes.get(el);
        if (!had) run.boxes.set(el, { chrome, path: [[t, ...at]] });
        else if (had.path.at(-1).slice(1).some((v, i) => Math.abs(v - at[i]) > 1)) had.path.push([t, ...at]);
      };
      if (up) for (const el of [...page.querySelectorAll('*')].slice(0, 2500)) look(el, false);
      for (const el of document.querySelectorAll(CHROME)) if (!page?.contains(el) || up) look(el, true);
      const bar = outer && up ? outer.offsetWidth - outer.clientWidth : null;
      run.frames.push([t, up, staying, outlined || leaving, count, bar]);
      requestAnimationFrame(() => chan.port2.postMessage(0));
    };
    chan.port1.onmessage = take;
    requestAnimationFrame(() => chan.port2.postMessage(0));
  };
  R.read = (t0) => {
    const run = R.run, frames = run?.frames || [], out = { shifts: R.shifts.filter((s) => s.t >= t0 && s.on.length), long: R.long.filter((l) => l[0] + l[1] >= t0).map((l) => [Math.round(l[0] - t0), Math.round(l[1])]), loaf: R.loaf.filter((l) => l.t + l.d >= t0).map((l) => ({ ...l, t: Math.round(l.t - t0), d: Math.round(l.d) })) };
    out.shifts = out.shifts.map((s) => `${Math.round(s.t - t0)}ms ${s.v.toFixed(4)} ${s.on.join(' | ')}`);
    if (run) {
      const full = Math.max(1, frames.filter((f) => f[0] > R.most - 300).map((f) => f[4]).sort((a, b) => a - b).at(-1) || frames.at(-1)?.[4] || 1);
      out.shown = run.shown;
      out.blank = frames.filter((f) => !f[1] && !f[2] && !f[3]).length;
      out.half = frames.filter((f) => f[1] && !f[3] && f[4] < full / 2).length;
      out.gap = Math.max(0, ...frames.slice(1).map((f, i) => f[0] - frames[i][0]));
      out.bars = new Set(frames.map((f) => f[5]).filter((v) => v != null)).size > 1;
      const went = (chrome) => [...run.boxes].filter(([, b]) => b.chrome === chrome && b.path.length > 1).map(([el, b]) => ({ el, on: name(el), by: Math.max(...b.path.slice(1).map((p) => Math.max(...p.slice(1).map((v, i) => Math.abs(v - b.path[0][i + 1]))))), path: b.path }));
      const top = (l) => l.filter((m) => !l.some((o) => o !== m && o.el.contains(m.el) && JSON.stringify(o.path.map((p) => [p[0], p[1] - o.path[0][1], p[2] - o.path[0][2]])) === JSON.stringify(m.path.map((p) => [p[0], p[1] - m.path[0][1], p[2] - m.path[0][2]])))).sort((a, b) => b.by - a.by).map(({ on, by, path }) => ({ on, by, path: path.slice(0, 5).map((p) => p.join(',')).join(' > ') }));
      const inside = went(false), chrome = went(true);
      Object.assign(out, { moved: inside.length, chrome: chrome.length, jump: Math.max(0, ...inside.map((m) => m.by)), movedOn: top(inside).slice(0, 6), chromeOn: top(chrome).slice(0, 6) });
    }
    return out;
  };
}

const LAYOUT = new Set(['Layout', 'UpdateLayoutTree']);
async function traced(cdp, browser, act) {
  const events = [];
  const got = (p) => events.push(...p.value);
  cdp.on('Tracing.dataCollected', got);
  await cdp.send('Tracing.start', { transferMode: 'ReportEvents', categories: 'devtools.timeline,disabled-by-default-devtools.timeline,disabled-by-default-devtools.timeline.stack' });
  const out = await act();
  const done = new Promise((r) => cdp.once('Tracing.tracingComplete', r));
  await cdp.send('Tracing.end');
  await done;
  cdp.off('Tracing.dataCollected', got);
  const by = new Map(), open = new Map();
  const count = (e, dur) => {
    const stack = e.args?.beginData?.stackTrace || e.args?.data?.stackTrace;
    if (!stack?.length || dur < 1) return;
    const at = stack.slice(0, 3).map((f) => `${(f.url || '').split('/').pop().split('?')[0]}:${f.lineNumber}:${f.functionName || '(anon)'}`).join(' < ');
    const row = by.get(at) || { ms: 0, n: 0 }; row.ms += dur; row.n += 1; by.set(at, row);
  };
  for (const e of events.sort((a, b) => a.ts - b.ts)) {
    if (!LAYOUT.has(e.name)) continue;
    if (e.ph === 'X') count(e, e.dur / 1000);
    else if (e.ph === 'B') open.set(e.name + e.tid, e);
    else if (e.ph === 'E' && open.has(e.name + e.tid)) { const b = open.get(e.name + e.tid); open.delete(e.name + e.tid); count(b, (e.ts - b.ts) / 1000); }
  }
  out.forced = [...by].map(([at, r]) => [Math.round(r.ms), r.n, at]).sort((a, b) => b[0] - a[0]).filter((r) => r[0] >= 2);
  return out;
}

(async () => {
  const rows = [];
  for (const W of list('W', '1920').map(Number)) for (const CPU of list('CPU', '1').map(Number)) for (const SIDE of list('SIDE', 'open')) for (const MODE of MODES) {
    const phone = W < 600;
    process.env.CPU = String(CPU);
    const { browser, ctx, page } = await boot({ viewport: { width: W, height: phone ? 844 : W > 1500 ? 1080 : 900 }, ...(phone ? { hasTouch: true, isMobile: true } : {}), ...(process.env.REDUCED ? { reducedMotion: 'reduce' } : {}) });
    await page.evaluate(({ plain, side }) => {
      for (const id of ['sidebar', 'chat-sidebar', 'doc-sidebar', 'skills-sidebar']) prefs.set(`sidebar-collapsed:${id}`, side === 'folded' ? '1' : '0');
      if (plain) return;
      prefs.set('glass', 'on'); prefs.set('bgArt', 'on'); applyAppearance(); startBgArt?.();
    }, { plain: !!process.env.PLAIN, side: SIDE });
    const settle = CPU > 1 ? 2000 : 900, most = CPU > 1 ? 2600 : 1500;
    const ready = async () => { await page.evaluate(recorder); await page.evaluate((m) => { __tm.most = m; }, most); };
    await ready();
    const cdp = await ctx.newCDPSession(page);
    if (CPU > 1) await cdp.send('Emulation.setCPUThrottlingRate', { rate: CPU });
    const errors = [];
    page.on('pageerror', (e) => errors.push(e.message));
    const press = async (group, name, visit) => {
      const spec = GROUPS[group], sel = spec.button(name);
      await page.evaluate((s) => document.querySelector(s)?.scrollIntoView({ block: 'nearest', inline: 'nearest' }), sel);
      const spot = await page.evaluate((s) => { const b = document.querySelector(s), r = b?.getBoundingClientRect(); return b && { x: r.x + r.width / 2, y: r.y + r.height / 2, seen: r.width > 0 && document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2)?.closest('button') === b }; }, sel);
      if (!spot) return console.log(`no button: ${sel}`);
      if (spot.seen) await page.mouse.move(spot.x, spot.y);
      await page.waitForTimeout(150);
      const act = async () => {
        const t0 = await page.evaluate(({ s, tab, sample }) => { if (sample) __tm.sample(s, tab); return performance.now(); }, { s: spec.page(name), tab: sel, sample: MODE === 'move' });
        if (spot.seen) phone ? await page.touchscreen.tap(spot.x, spot.y) : await page.mouse.click(spot.x, spot.y);
        else await page.evaluate((s) => setTimeout(() => document.querySelector(s).click()), sel);
        await page.waitForTimeout(MODE === 'move' ? most + 60 : settle + 300);
        return page.evaluate((t) => __tm.read(t), t0);
      };
      const got = process.env.TRACE && MODE === 'time' ? await traced(cdp, browser, act) : await act();
      const row = { W, CPU, SIDE, MODE, group, name, visit, ...got };
      row.task = Math.max(0, ...got.long.map((l) => l[1]));
      row.sum = got.long.reduce((n, l) => n + l[1], 0);
      rows.push(row);
      const at = `${W}/${CPU}x/${SIDE} ${(`${group}:${name}`).padEnd(20)} ${visit.padEnd(4)}`;
      if (MODE === 'move') {
        console.log(`${at} page ${String(got.shown).padStart(4)}  blank ${got.blank} half ${got.half}  moved ${got.moved} jump ${got.jump}  chrome ${got.chrome}${got.bars ? ' SCROLLBAR' : ''}  gap ${got.gap}  shifts ${got.shifts.length}`);
        if (process.env.VERBOSE) { for (const m of got.movedOn) console.log(`      ${m.on} by ${m.by}: ${m.path}`); for (const m of got.chromeOn) console.log(`      chrome ${m.on} by ${m.by}: ${m.path}`); for (const s of got.shifts.slice(0, 5)) console.log(`      shift ${s.slice(0, 420)}`); }
      } else {
        const scripts = got.loaf.flatMap((l) => l.s).sort((a, b) => b.d - a.d);
        console.log(`${at} task ${String(row.task).padStart(4)}  all ${String(row.sum).padStart(4)}  script ${String(scripts[0]?.d || 0).padStart(4)}  forced ${scripts.reduce((n, s) => n + s.f, 0)}  ${scripts.slice(0, 3).map((s) => `${s.at} ${s.d}/${s.f}`).join('; ')}`);
        if (got.forced) for (const f of got.forced.slice(0, +(process.env.TOP || 6))) console.log(`      ${f[0]}ms x${f[1]}  ${f[2]}`);
      }
      await page.waitForTimeout(MODE === 'move' ? 150 : 0);
    };
    for (const group of list('GROUPS', 'tabs,notes,library')) {
      const spec = GROUPS[group];
      for (const visit of VISITS) {
        if (visit === 'warm') {
          await page.reload({ waitUntil: 'domcontentloaded' });
          await page.waitForFunction(() => !document.documentElement.classList.contains('shell-curtain') && document.getElementById('lock-overlay')?.classList.contains('hidden'), null, { timeout: 20000 });
          await page.waitForTimeout(3000);
          await ready();
        }
        if (group === 'tabs') await page.evaluate(() => switchTab('dashboard'));
        else if (spec.open === 'settings') await page.evaluate(() => { if (document.getElementById('settings-modal')?.classList.contains('hidden') !== false) return openSettingsModal('general'); });
        else await page.evaluate((o) => switchTab(o), spec.open);
        await page.waitForTimeout(settle);
        for (const name of spec.names) if (!ONLY.length || ONLY.includes(name)) await press(group, name, visit);
      }
      if (spec.open === 'settings') { await page.keyboard.press('Escape'); await page.waitForTimeout(500); }
    }
    if (errors.length) console.log(`PAGE ERRORS ${errors.length}: ${errors[0]}`);
    await browser.close();
  }
  if (process.env.JSON) require('fs').writeFileSync(process.env.JSON, JSON.stringify(rows));
  const mv = rows.filter((r) => r.MODE === 'move'), tm = rows.filter((r) => r.MODE === 'time');
  const over = (l, f) => l.filter(f).length;
  if (mv.length) console.log(`${mv.length} switches: moved ${over(mv, (r) => r.moved)}, chrome ${over(mv, (r) => r.chrome || r.bars)}, blank ${over(mv, (r) => r.blank)}, half ${over(mv, (r) => r.half)}, shifts ${over(mv, (r) => r.shifts.length)}`);
  for (const c of new Set(tm.map((r) => r.CPU))) { const l = tm.filter((r) => r.CPU === c), bar = c > 1 ? 150 : 50; console.log(`${c}x: ${over(l, (r) => r.task > bar)} of ${l.length} with a task over ${bar} ms, worst ${Math.max(...l.map((r) => r.task))}`); }
})().catch((e) => { console.error(e); process.exitCode = 1; });
