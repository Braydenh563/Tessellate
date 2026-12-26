// How a page arrives: one piece, in its place, never blank (docs/DESIGN.md "A page arrives", the owner 2026-12-22:
// "it like shows panel at a time starting with the top"). Every page is opened cold, then left and come back to,
// while the compositor's own frames are kept (CDP screencast). From the frames, not the DOM:
//   pieces  bursts of change over 1% of the page, 110 ms of stillness apart; a burst over 350 ms counts again
//   blank   ms with under 8% of the final page's detail on screen (from the lock screen or the splash: once that leaves)
//   first   ms to the page's own content (KEY below, drawn at half opacity or more)
//   shift   layout shift, input or not (under: behind the splash or the lock, which nobody sees);  long: the longest task;  done: the last burst's end
//   BASE=http://127.0.0.1:8812 node scratchpad/ui-sweeps/pagearrive.js
// WIDTH=390, THEME=dark, CPU=4, API=400 (ms added to every read; 300-1500: each its own, the same every run), PAGES=dashboard,notes, SHEET=<dir> (a contact
// sheet per arrival, 50 ms a frame, wider past 1.8 s), VISITS=cold,warm,back, JSON=<file>, WHY=1 (what each burst was). GATE=1 exits 1 over the limits.
// Not counted: stars drifting in the constellation, and the graph's map settling where it stands once it has shown for 150 ms
// (the movement is wanted, INBOX 775). RAW=1 counts both, to see what that leaves out.
const { playwright: { chromium }, quietFirstRun, fillLock } = require('./lib.js');
const fs = require('fs');
const BASE = process.env.BASE || 'http://127.0.0.1:8781';
const WIDTH = +(process.env.WIDTH || 1440), PHONE = WIDTH < 600, HEIGHT = PHONE ? 844 : 900;
const CPU = +(process.env.CPU || 1), [API, API_MOST = API] = (process.env.API || '0').split('-').map(Number), WINDOW = +(process.env.WINDOW || (API_MOST > 1000 ? 7000 : CPU > 1 || API ? 4000 : 2600)), RAW = !!process.env.RAW;
//: Two where the wait is longer than the hold: the outline, then the page. A slowed server or processor, and three pages on
//: their first ever visit: two load their own engine and lay out a map (not warmed ahead: hub decision, L-general-154), one reads every note.
//: A space switch at 2,200 notes is longer than the hold too: the outline, then the page.
//: And a profile's first two openings on a slow server, before anything is remembered.
const LIMIT = { pieces: (r) => (API && /^(unlock|reload)$/.test(r.visit) ? 4 : API || r.visit.startsWith('space') || CPU > 1 || (r.visit === 'cold' && /^(graph|board|lib-contents)$/.test(r.name)) ? 2 : 1), shift: 0.02, blank: 0 };
const KEY = {
  dashboard: '#dash-grid .dash-widget .dash-body > :not(.skeleton)', notes: '#entry-list > li:not(.skeleton), #empty-message:not(.hidden)', ask: '#ask',
  chat: '#chat-input', timeline: '#timeline-feed .timeline-rows > *, #tab-timeline .empty-state:not(.hidden)',
  reminders: '#reminder-groups > :not(.skeleton), #tab-reminders .empty-state:not(.hidden)', graph: '#graph-box canvas, #tab-graph .empty-state:not(.hidden)',
  library: '#library-view-documents .library-card, #library-view-documents .empty-state:not(.hidden)', settings: '.modal-nav button',
  board: '#wb-canvas-view svg', document: '.cm-content',
};
const PAGES = [
  ['notes', '#/notes'], ['ask', '#/notes/ask'], ['chat', '#/chat'], ['timeline', '#/timeline'], ['reminders', '#/reminders'], ['graph', '#/graph'],
  ['library', '#/library'], ['lib-docs', '#/library/documents'], ['lib-boards', '#/library/boards'], ['lib-images', '#/library/images'],
  ['lib-files', '#/library/files'], ['lib-recordings', '#/library/recordings'], ['lib-skills', '#/library/skills'], ['lib-links', '#/library/links'],
  ['lib-contacts', '#/library/contacts'], ['lib-contents', '#/library/contents'], ['documents', '#/docs'], ['document', 'doc'], ['board', 'board'], ['settings', 'settings'], ['set-skills', 'settings:skills'], ['set-extras', 'settings:extras'], ['set-about', 'settings:about'], ['dashboard', '#/dashboard'],
];
const want = (process.env.PAGES || '').split(',').filter(Boolean);
const wanted = (name) => !want.length || want.includes(name);

function record() {
  const log = (window.__arrive = { shifts: [], long: [], first: null });
  // A toast is not the page: it comes, leaves and changes corner by its own rule.
  // The placeholders' sweep of light is not an arrival: the last `@keyframes` of a name wins, so these empty ones still it.
  const still = new CSSStyleSheet(); still.replaceSync('@keyframes shimmer {} @keyframes skeleton-breathe {} #toast-box { display: none !important }'); document.adoptedStyleSheets = [still];
  const name = (n) => (!n ? '?' : n.id ? '#' + n.id : typeof n.className === 'string' && n.className ? '.' + n.className.split(' ')[0] : n.nodeName);
  // A pane held while it is left (`.page-staying`) goes from in the flow to fixed: on a phone the browser calls that a shift
  // though every part of it is where it was. So its parts are measured before the press, and only one that went is counted.
  const at = (n) => { const r = n.getBoundingClientRect(); return `${Math.round(r.x)},${Math.round(r.y)}`; };
  const stood = (n) => { const el = n?.nodeType === 1 ? n : n?.parentElement; return !!el?.closest('.page-staying') && log.was?.get(el) === at(el); };
  new PerformanceObserver((l) => { for (const e of l.getEntries()) if (!e.sources?.length || !e.sources.every((s) => stood(s.node))) log.shifts.push({ under: +getComputedStyle(document.querySelector('.tab-page:not(.hidden) > .tab-placeholder') || document.head).opacity > 0.9 && !!document.querySelector('.tab-page:not(.hidden) > .tab-placeholder'), t: performance.timeOrigin + e.startTime, v: e.value, on: (e.sources || []).slice(0, 3).map((s) => `${name(s.node)} ${Math.round(s.previousRect.y)}>${Math.round(s.currentRect.y)}`) }); }).observe({ type: 'layout-shift', buffered: true });
  new PerformanceObserver((l) => { for (const e of l.getEntries()) log.long.push({ t: performance.timeOrigin + e.startTime, d: e.duration }); }).observe({ type: 'longtask', buffered: true });
  log.watch = (sel) => {
    log.first = log.lift = log.clear = null;
    log.was = new Map([...document.querySelectorAll('.settings-section:not(.hidden), .settings-section:not(.hidden) *')].map((el) => [el, at(el)]));
    const own = (log.run = {});
    const look = () => {
      if (own !== log.run) return;
      const cover = !!document.querySelector('#boot-splash, #lock-overlay:not(.hidden, .lock-leaving)');
      // With motion off the cover goes in one step and is never seen leaving: gone is lifted too.
      if (!log.lift && (document.querySelector('.lock-leaving, #boot-splash.boot-splash-leaving') || (own.covered && !cover))) log.lift = performance.timeOrigin + performance.now();
      own.covered ||= cover;
      if (log.lift && !log.clear && ![...document.querySelectorAll('.lock-leaving, #boot-splash')].some((el) => el.checkVisibility() && getComputedStyle(el).opacity >= 0.5)) log.clear = performance.timeOrigin + performance.now();
      if (!log.first) for (const el of [...document.querySelectorAll(sel)].slice(0, 12)) {
        if (!el.checkVisibility({ opacityProperty: true, visibilityProperty: true })) continue;
        let op = 1;
        for (let n = el; n && n !== document.body; n = n.parentElement) op *= +getComputedStyle(n).opacity;
        const lock = document.getElementById('lock-overlay');
        const covered = lock && !lock.classList.contains('hidden') ? 1 - getComputedStyle(lock).opacity : 1;
        if (op * covered >= 0.5) { log.first = performance.timeOrigin + performance.now(); break; }
      }
      if (!log.first || document.getElementById('boot-splash')) requestAnimationFrame(look); //: the splash can still be there: an empty notebook was drawn under it
    };
    requestAnimationFrame(look);
  };
}

// In a page of its own: the frames as small grey pictures, and what changed between them.
async function analyse({ frames, t0, from, clear, end, box, masks, skies, maps, first, vw, sheet }) {
  const COLS = 96, ROWS = Math.round((COLS * box.h) / box.w), SUB = 3;
  const cv = new OffscreenCanvas(COLS * SUB, ROWS * SUB), cx = cv.getContext('2d', { willReadFrequently: true });
  const load = async (f) => createImageBitmap(await (await fetch(`data:image/jpeg;base64,${f.data}`)).blob());
  const pics = [];
  for (const f of frames) pics.push({ t: f.t - t0, bmp: await load(f) });
  const inside = (list) => (c, r) => list.some((m) => { const x = box.x + ((c + 0.5) / COLS) * box.w, y = box.y + ((r + 0.5) / ROWS) * box.h; return x > m.x - 12 && x < m.x + m.w + 12 && y > m.y - 12 && y < m.y + m.h + 12; });
  const cells = (list) => Array.from({ length: COLS * ROWS }, (_, i) => inside(list)(i % COLS, Math.floor(i / COLS)));
  const mask = cells(masks), sky = cells(skies), skyCount = sky.filter(Boolean).length, map = cells(maps);
  const grey = (bmp) => {
    const k = bmp.width / vw;
    cx.drawImage(bmp, box.x * k, box.y * k, box.w * k, box.h * k, 0, 0, cv.width, cv.height);
    const d = cx.getImageData(0, 0, cv.width, cv.height).data, g = new Float32Array(cv.width * cv.height);
    for (let i = 0; i < g.length; i++) g[i] = d[i * 4] * 0.3 + d[i * 4 + 1] * 0.59 + d[i * 4 + 2] * 0.11;
    return g;
  };
  const tiles = (g, fn) => { const out = []; for (let r = 0; r < ROWS; r++) for (let c = 0; c < COLS; c++) { if (mask[r * COLS + c]) continue; const px = []; for (let y = 0; y < SUB; y++) for (let x = 0; x < SUB; x++) px.push((r * SUB + y) * cv.width + c * SUB + x); if (fn(px)) out.push(r * COLS + c); } return out; };
  const detail = (g) => tiles(g, (px) => { let lo = 255, hi = 0; for (const i of px) { lo = Math.min(lo, g[i]); hi = Math.max(hi, g[i]); } return hi - lo > 5; }).length;
  const total = mask.filter((m) => !m).length;
  let prev = null; const steps = [], details = [];
  for (const p of pics) {
    const g = grey(p.bmp);
    if (prev) {
      let moved = 0; // the constellation's stars drift by themselves; its picture coming, going or blanking moves the whole of it
      let ch = tiles(g, (px) => { let d = 0; for (const i of px) d += Math.abs(g[i] - prev[i]); return d / px.length > 2.5; });
      if (skyCount) for (let i = 0; i < g.length; i++) if (sky[Math.floor(i / cv.width / SUB) * COLS + Math.floor((i % cv.width) / SUB)]) moved += Math.abs(g[i] - prev[i]) / (skyCount * SUB * SUB);
      if (moved < 1) ch = ch.filter((i) => !sky[i]);
      if (first && p.t > first + 150) ch = ch.filter((i) => !map[i]); // a map on screen settles where it stands (INBOX 775)
      steps.push({ t: p.t, ch });
    }
    details.push({ t: p.t, n: detail(g) });
    prev = g;
  }
  // What never stops moving (a clock's colon, the companion, the drawn emblem) is not an arrival.
  const late = new Map(); for (const s of steps) if (s.t > end - 500) for (const i of s.ch) late.set(i, (late.get(i) || 0) + 1);
  const noisy = new Set([...late].filter(([, n]) => n > 2).map(([i]) => i));
  const bursts = [];
  for (const s of steps) {
    if (s.t < from) continue; // before the lock lifts, only its own button moves
    const ch = s.ch.filter((i) => !noisy.has(i));
    if (ch.length < total * 0.003) continue;
    const last = bursts.at(-1);
    if (last && s.t - last.to < 110) { last.to = s.t; ch.forEach((i) => last.set.add(i)); } else bursts.push({ from: s.t, to: s.t, set: new Set(ch) });
  }
  const real = bursts.filter((b) => b.set.size >= total * 0.01).map((b) => {
    const xs = [...b.set].map((i) => i % COLS), ys = [...b.set].map((i) => Math.floor(i / COLS));
    const at = (v, k) => v.sort((p, q) => p - q)[Math.floor(v.length * k)];
    return { from: Math.round(b.from), to: Math.round(b.to), area: +((100 * b.set.size) / total).toFixed(1), box: [at(xs, 0.05) / COLS, at(ys, 0.05) / ROWS, at(xs, 0.95) / COLS, at(ys, 0.95) / ROWS].map((v) => +v.toFixed(2)) };
  });
  const final = details.at(-1)?.n || 0;
  let blank = 0;
  if (clear) from = details.find((d) => d.t >= clear)?.t ?? clear; // until the lock or the splash is half gone, it is what shows
  details.forEach((d, i) => { const at = Math.max(0, from, d.t), to = Math.min(end, details[i + 1]?.t ?? end); if (to > at && d.n < final * 0.08) blank += to - at; });
  let png = null;
  if (sheet) {
    const w = vw < 600 ? 130 : 240, h = Math.round((w * pics[0].bmp.height) / pics[0].bmp.width), per = vw < 600 ? 12 : 6, step = Math.max(50, Math.ceil(end / 1800) * 50), count = Math.ceil(end / step);
    const s = new OffscreenCanvas(per * (w + 6), Math.ceil(count / per) * (h + 18)), x = s.getContext('2d');
    x.fillStyle = '#888'; x.fillRect(0, 0, s.width, s.height); x.fillStyle = '#000'; x.font = '11px sans-serif';
    for (let i = 0; i < count; i++) { const f = pics.filter((p) => p.t <= i * step).at(-1) || pics[0]; const px = (i % per) * (w + 6), py = Math.floor(i / per) * (h + 18); x.fillText(`${i * step} ms`, px + 2, py + 11); x.drawImage(f.bmp, px, py + 14, w, h); }
    const buf = new Uint8Array(await (await s.convertToBlob()).arrayBuffer()); png = ''; for (let i = 0; i < buf.length; i += 8192) png += String.fromCharCode(...buf.subarray(i, i + 8192)); png = btoa(png);
  }
  return { bursts: real, blank: Math.round(blank), png };
}

(async () => {
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: WIDTH, height: HEIGHT }, serviceWorkers: 'block', ...(PHONE ? { hasTouch: true, isMobile: true } : {}), ...(process.env.REDUCED ? { reducedMotion: 'reduce' } : {}) });
  await quietFirstRun(ctx);
  await ctx.addInitScript((theme) => { try { for (const [k, v] of Object.entries({ theme, onboardingDone: '1', tourDone: '1', 'nm-buddy-hint': 'done' })) localStorage.setItem(k, v); } catch (e) {} }, process.env.THEME || 'light');
  await ctx.addInitScript(record);
  const page = await ctx.newPage();
  const lab = await browser.newPage();
  const errors = [];
  page.on('pageerror', (e) => errors.push(e.message));
  if (API) await page.route((url) => !/\.(js|css|woff2?|svg|png|ico|webmanifest|html|mjs|json)$/.test(url.pathname) && url.pathname !== '/', async (route) => { await new Promise((r) => setTimeout(r, API + [...route.request().url()].reduce((n, c) => (n * 31 + c.charCodeAt()) % 9973, 7) % (API_MOST - API + 1))); route.continue().catch(() => {}); });
  const cdp = await ctx.newCDPSession(page);
  if (CPU > 1) await cdp.send('Emulation.setCPUThrottlingRate', { rate: CPU });
  let frames = null;
  cdp.on('Page.screencastFrame', (f) => { cdp.send('Page.screencastFrameAck', { sessionId: f.sessionId }).catch(() => {}); if (frames) frames.push({ t: f.metadata.timestamp * 1000, data: f.data }); });
  const rows = [];

  async function arrival(name, visit, key, act, ms = WINDOW) {
    frames = [];
    await cdp.send('Page.startScreencast', { format: 'jpeg', quality: 60, maxWidth: PHONE ? 390 : 720, maxHeight: 900, everyNthFrame: 1 });
    await page.waitForTimeout(150);
    const t0 = await act(key);
    await page.waitForTimeout(ms);
    await cdp.send('Page.stopScreencast');
    const mine = frames; frames = null;
    const seen = await page.evaluate((t) => {
      const box = (el) => { const r = el.getBoundingClientRect(); return { x: r.x, y: r.y, w: r.width, h: r.height }; };
      const modal = document.querySelector('#settings-modal:not(.hidden) .modal-card, #settings-modal:not(.hidden) .card');
      const tab = document.getElementById(`tab-${document.body.dataset.tab}`);
      const b = box(modal || tab); b.y = Math.max(0, b.y); b.h = Math.min(innerHeight - b.y, b.h); b.x = Math.max(0, b.x); b.w = Math.min(innerWidth - b.x, b.w);
      const log = window.__arrive;
      return { box: b, masks: [...document.querySelectorAll('#nm-buddy, #dash-hero-emblem, #dash-clock')].filter((e) => e.offsetWidth).map(box), first: log.first, lift: log.lift, clear: log.clear, maps: [...document.querySelectorAll('#graph-box canvas')].filter((e) => e.offsetWidth).map(box), skies: [...document.querySelectorAll('.art-holder')].filter((e) => e.offsetWidth).map(box), shifts: log.shifts.filter((s) => s.t >= t), long: Math.round(Math.max(0, ...log.long.filter((l) => l.t >= t - 20).map((l) => l.d))) };
    }, t0);
    const got = await lab.evaluate(analyse, { frames: mine, t0, from: seen.lift && /unlock|reload/.test(visit) ? seen.lift - t0 - 20 : 0, clear: seen.lift ? (seen.clear || seen.lift) - t0 : 0, skies: RAW ? [] : seen.skies, maps: seen.maps, first: !RAW && seen.first && seen.first - t0, end: ms, box: seen.box, masks: seen.masks, vw: WIDTH, sheet: !!process.env.SHEET });
    if (got.png) { fs.mkdirSync(process.env.SHEET, { recursive: true }); fs.writeFileSync(`${process.env.SHEET}/${name}-${visit}.png`, Buffer.from(got.png, 'base64')); }
    // What moved while the splash or the lock still covered the window whole was seen by nobody: kept apart (`under`).
    // So is what moved under the page's own outline while that was opaque.
    const hidden = (s) => s.under || (/unlock|reload|space/.test(visit) && seen.lift && s.t < seen.lift);
    const under = seen.shifts.filter(hidden).reduce((n, s) => n + s.v, 0);
    seen.shifts = seen.shifts.filter((s) => !hidden(s));
    const pieces = got.bursts.reduce((n, b) => n + Math.max(1, Math.ceil((b.to - b.from) / 350)), 0);
    const row = { name, visit, pieces, shift: +seen.shifts.reduce((n, s) => n + s.v, 0).toFixed(3), under: +under.toFixed(3), blank: got.blank, first: seen.first ? Math.round(seen.first - t0) : null, done: got.bursts.at(-1)?.to ?? 0, long: seen.long, bursts: got.bursts, shifts: seen.shifts.filter((s) => s.v > 0.002).map((s) => `${Math.round(s.t - t0)}ms ${s.v.toFixed(3)} ${s.on.join(', ')}`) };
    rows.push(row);
    console.log(`${(name + ' ' + visit).padEnd(24)} pieces ${pieces}  shift ${row.shift.toFixed(3)}  blank ${String(row.blank).padStart(4)}  first ${String(row.first).padStart(5)}  done ${String(row.done).padStart(5)}  long ${String(row.long).padStart(4)}${under ? `  under ${under.toFixed(3)}` : ''}`);
    if (process.env.WHY) { for (const b of got.bursts) console.log(`    ${b.from}-${b.to} ms  ${b.area}%  ${b.box}`); for (const s of row.shifts) console.log(`    shift ${s}`); }
  }
  const go = (hash) => (key) => page.evaluate(({ hash, key }) => {
    const t = performance.timeOrigin + performance.now();
    window.__arrive.watch(key);
    if (hash === 'settings') document.getElementById('settings-btn').click(); else if (hash.startsWith('settings:')) showSettingsSection(hash.slice(9)); else if (hash.startsWith('space:')) {
      const held = document.startViewTransition; //: what moves while the old page's picture is up is under it, as behind the lock
      document.startViewTransition = (run) => { document.startViewTransition = held; const fade = document.startViewTransition(run); fade.ready.then(() => { window.__arrive.lift = performance.timeOrigin + performance.now() + 17; }); return fade; };
      setActiveSpace(hash.slice(6));
    } else location.hash = hash;
    return t;
  }, { hash, key });

  // The lock screen to the dashboard, the first thing anyone sees; then a reload with the session live (the splash, then the
  // dashboard). Twice: the second is a profile that has been opened before (`page-ahead.js` and the outline remember the last ones).
  const locked = async () => {
    await page.waitForFunction(() => { const f = document.getElementById('lock-password'); return f && f.offsetParent && !document.getElementById('boot-splash'); }, null, { timeout: 30000 });
    await page.waitForTimeout(700);
    await page.fill('#lock-password', process.env.PW || 'testpassword123');
  };
  await page.goto(`${BASE}/`, { waitUntil: 'domcontentloaded' });
  await locked();
  if (wanted('dashboard')) {
    for (const time of ['', '-2']) {
      if (time) { await page.evaluate(() => localStorage.removeItem('token')); await page.reload({ waitUntil: 'domcontentloaded' }); await locked(); }
      await arrival('dashboard', `unlock${time}`, KEY.dashboard, (key) => page.evaluate((key) => { const t = performance.timeOrigin + performance.now(); window.__arrive.watch(key); document.getElementById('lock-submit').click(); return t; }, key), WINDOW + 1200);
      await arrival('dashboard', `reload${time}`, KEY.dashboard, async (key) => { const t = Date.now(); await page.reload({ waitUntil: 'commit' }); await page.waitForFunction(() => window.__arrive); await page.evaluate((k) => window.__arrive.watch(k), key); return t; }, WINDOW + 1800);
    }
  } else await fillLock(page);
  await page.mouse.move(1, 1); //: resting on a row, its own look came and went with a switch
  await page.waitForFunction(() => document.getElementById('lock-overlay').classList.contains('hidden'), null, { timeout: 30000 });
  await page.waitForTimeout(1200);
  const ids = await page.evaluate(async () => {
    const [docs, boards] = await Promise.all([apiJson('/documents').catch(() => []), apiJson('/whiteboard/boards').catch(() => [])]);
    const first = (v) => (Array.isArray(v) ? v : v.documents || v.items || v.boards || []).find((x) => x.id)?.id;
    return { doc: first(docs), board: first(boards) };
  });
  const paths = { doc: ids.doc && `#/docs/${ids.doc}`, board: ids.board && `#/library/board/${ids.board}` };
  for (const visit of (process.env.VISITS || 'cold,back').split(',')) {
    if (visit === 'warm') { // the code is cached, the page has never been drawn
      await page.goto('about:blank');
      await page.goto(`${BASE}/#/dashboard`, { waitUntil: 'domcontentloaded' });
      await page.waitForFunction(() => document.getElementById('lock-overlay')?.classList.contains('hidden') && !document.documentElement.classList.contains('shell-curtain') && !document.getElementById('boot-splash'), null, { timeout: 30000 });
      await page.waitForTimeout(1500);
    }
    for (const [name, hash] of PAGES) {
      if (!wanted(name)) continue;
      const to = hash in paths ? paths[hash] : hash;
      if (!to || (name === 'dashboard' && visit !== 'back')) continue;
      //: Left from a quiet page: Reminders has the least of its own to move.
      await page.evaluate((away) => { location.hash = away; }, name === 'reminders' ? '#/timeline' : '#/reminders');
      await page.waitForTimeout(CPU > 1 || API ? 1700 : 700); // the page left is still: its own late rows are not the next one's
      if (name.startsWith('set-')) { await page.evaluate(() => openSettingsModal('general')); await page.waitForTimeout(CPU > 1 || API ? 3000 : 1500); await page.evaluate((s) => document.querySelector(`#settings-nav button[data-section="${s}"]`)?.scrollIntoView({ block: 'center' }), name.slice(4)); await page.waitForTimeout(200); }
      await arrival(name, visit, KEY[name] || (name.startsWith('set-') && `#settings-${name.slice(4)} > :not(.hidden)`) || (name.startsWith('lib-') ? '.library-view-section:not(.hidden) :is(li, .library-card, .card, .empty-state, tr, [data-id])' : '#tab-' + name), go(to));
      if (visit === 'back' && /^(dashboard|notes|timeline|reminders|library)$/.test(name)) { // and the same page in another space, and back
        await page.waitForTimeout(1500);
        for (const [as, id] of [['space', 'work'], ['space-back', 'all']]) await arrival(name, as, 'body', go(`space:${id}`));
      }
      if (/^set/.test(name)) { await page.keyboard.press('Escape'); await page.waitForTimeout(400); }
    }
  }
  await browser.close();
  if (process.env.JSON) fs.writeFileSync(process.env.JSON, JSON.stringify({ width: WIDTH, cpu: CPU, api: API, theme: process.env.THEME || 'light', rows }, null, 1));
  const bad = rows.filter((r) => r.pieces > LIMIT.pieces(r) || r.shift >= LIMIT.shift || r.blank > LIMIT.blank);
  console.log(`${rows.length} arrivals, ${bad.length} over the limits (pieces 1, or 2 with the outline; shift ${LIMIT.shift}, blank ${LIMIT.blank} ms), ${errors.length} page errors${errors.length ? ': ' + errors[0] : ''}`);
  if (process.env.GATE && (bad.length || errors.length)) { for (const r of bad) console.log('FAIL', r.name, r.visit, JSON.stringify(r.bursts), r.shifts.join(' | ')); process.exitCode = 1; }
})().catch((e) => { console.error(e); process.exitCode = 1; });
