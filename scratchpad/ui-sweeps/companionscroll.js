// INBOX 426 g/m/n/o: a scroll trace. The companion is put on a note card,
// the notes list is scrolled with the wheel down and back, and every frame
// records the companion's box, its card's box and its opacity. First the
// card itself is moved by a 2.4s transform transition (longer than the
// follow loop's own 1.5s window) and back, which is the transform case.
// Every frame is read after that frame's callbacks have all run (a task
// queued from the frame), so the trace sees what was painted, whichever
// callback happened to be registered first.
// Env: TAB (notes), CARD (selector of the panels to perch on), KIND (me,
// atlas), OUT (json path), SHOT (png prefix), OLD=1 (turn the per-frame
// follow of an animating panel off, for a before). Exits 1 when the companion
// leaves its panel by more than 2px (the point it touches it), jumps more than 45px in a frame beyond
// what its panel moved, or is ever drawn at less than full opacity.
const fs = require('fs');
const { boot, fillLock, watchMoves } = require('./lib.js');
const OUT = process.env.OUT || `${process.env.SCRATCH || require('os').tmpdir()}/companion-scroll-trace.json`;
const SHOT = process.env.SHOT || '';
(async () => {
  const { browser, page, ctx } = await boot({ viewport: { width: 1440, height: 900 } });
  // RATE=4: the runner's speed (CI failed once at it, the card's own redraw landing late).
  if (process.env.RATE) await (await ctx.newCDPSession(page)).send('Emulation.setCPUThrottlingRate', { rate: Number(process.env.RATE) });
  // Enough notes to scroll.
  const have = await page.evaluate(async () => (await apiJson('/entries?limit=50')).length || 0).catch(() => -1);
  if (have >= 0 && have < 14) {
    await page.evaluate(async (n) => {
      for (let i = 0; i < n; i += 1) {
        await apiJson('/entries', { method: 'POST', body: JSON.stringify({ content: `Scroll probe note ${i}. A line of words so the card has a body to it, and a second sentence for height.` }) });
      }
    }, 16 - have);
    // The app polls for changes made elsewhere (/entries/changes, about every 10s) and re-renders the list when it
    // finds them: notes this run just made would replace the card the buddy is glued to mid-run on a fresh data dir
    // (a 390px jump when it was lost). Load the page again, so it has them from the start.
    await page.reload({ waitUntil: 'domcontentloaded' });
    await page.waitForTimeout(800);
    if (await page.isVisible('#lock-password')) { await fillLock(page, 'testpassword123'); }
    await page.waitForFunction(() => typeof revealTab === 'function' && typeof ensureModule === 'function', null, { timeout: 20000 });
    await page.waitForTimeout(1500);
  }
  await page.evaluate(async (k) => { await ensureModule('settingsControls'); const b = $('avatar-buddy'); b.value = k; b.dispatchEvent(new Event('change', { bubbles: true })); }, process.env.KIND || 'me');
  await page.evaluate(() => localStorage.removeItem('nm-buddy-spots'));
  await page.evaluate((t) => revealTab(t), process.env.TAB || 'notes');
  await page.waitForTimeout(1000);
  await page.evaluate(() => typeof loadEntries === 'function' && loadEntries()).catch(() => {});
  await page.waitForTimeout(2000);
  const setup = await page.evaluate((sel) => {
    const cards = [...document.querySelectorAll(sel)].filter((el) => { const r = el.getBoundingClientRect(); return r.width > 200 && r.top > 360 && r.top < 560; });
    const card = cards[0];
    if (!card) return { error: 'no card', count: document.querySelectorAll('#tab-notes .entry').length };
    card.dataset.probeCard = '1';
    const r = card.getBoundingClientRect();
    const buddy = document.getElementById('nm-buddy');
    // Where a drop just above the card's top edge lands, as if dragged there.
    nameMarkBuddyIndexReset();
    // Along the edge until it is a card's: over a chip of the card above it goes to the bar, and a run on the bar
    // measured nothing and passed.
    const list = card.parentElement;
    for (const along of [360, 520, 600, 680, 240]) {
      nameMarkBuddyMoveTo(buddy, nameMarkBuddyDrop(Math.round(r.left + along), Math.round(r.top - 74)), true);
      if (nmb.glue && list.contains(nmb.glue.el)) break;
    }
    // The transform case moves the panel it is glued to, not the probe: a
    // drop can seat it on a neighbour (the sweep once moved the sidebar's
    // Uncategorised row, which `#tab-notes li` matched first).
    if (nmb.glue) { delete card.dataset.probeCard; nmb.glue.el.dataset.probeCard = '1'; }
    const x = nmb.x;
    const y = nmb.y;
    let s = card.parentElement;
    while (s && !(s.scrollHeight > s.clientHeight + 1 && /(auto|scroll)/.test(getComputedStyle(s).overflowY))) s = s.parentElement;
    return { error: nmb.glue && list.contains(nmb.glue.el) ? '' : 'not on a card', x, y, cardTop: r.top, scroller: s ? (s.id || s.className) : 'window', glued: !!nmb.glue, gluedTo: nmb.glue ? nmb.glue.el.className : '', sh: s ? s.scrollHeight : 0, ch: s ? s.clientHeight : 0 };
  }, process.env.CARD || '#entry-list > li');
  console.log('setup', JSON.stringify(setup));
  if (setup.error) { console.log('FAIL'); process.exitCode = 1; await browser.close(); return; }
  if (SHOT) await page.screenshot({ path: `${SHOT}-0.png`, clip: { x: setup.x - 200, y: Math.max(0, setup.y - 80), width: 460, height: 300 } });
  if (process.env.DEBUG_ANIM) await page.evaluate(() => { window.__debugAnimOn = true; });
  await watchMoves(page);
  await page.evaluate(() => {
    window.__trace = [];
    // DEBUG_ANIM=1: every animation started on it, and what placing it costs.
    if (window.__debugAnimOn) {
      window.__anims = [];
      const orig = Element.prototype.animate;
      Element.prototype.animate = function (kf, opts) {
        if (this.id === 'nm-buddy') window.__anims.push({ t: Math.round(performance.now()), kf: JSON.stringify(kf).slice(0, 160), d: typeof opts === 'object' ? opts.duration : opts, from: new Error().stack.split('\n').slice(2, 5).map((l) => l.trim().split(' ')[1]).join('<') });
        return orig.call(this, kf, opts);
      };
      window.__cost = {};
      for (const n of ['nmb.sweep.nameMarkBuddyBeat', 'placeNameMarkBuddy', 'nmb.sweep.nameMarkBuddyChoose', 'nmb.sweep.nameMarkBuddyObstacles', 'nameMarkBuddyMoveTo', 'nmb.sweep.nameMarkBuddyPerches', 'nmb.sweep.nameMarkBuddyEdges', 'nmb.sweep.nameMarkBuddyStillGood', 'nmb.sweep.nameMarkBuddyTick']) {
        const f = window[n];
        if (typeof f !== 'function') continue;
        window[n] = function (...a) { const t = performance.now(); try { return f.apply(this, a); } finally { const d = performance.now() - t; const c = window.__cost[n] || (window.__cost[n] = { n: 0, ms: 0, max: 0 }); c.n += 1; c.ms += d; c.max = Math.max(c.max, d); } };
      }
    }
    const card = document.querySelector('[data-probe-card]');
    const buddy = document.getElementById('nm-buddy');
    const face = buddy.querySelector('.nm-buddy-face');
    const loop = (t) => {
      if (!window.__stop) requestAnimationFrame(loop);
      setTimeout(() => record(t), 0);
    };
    const record = (t) => {
      const b = face.getBoundingClientRect();
      // Where it touches its panel, not its corner: the figure is scaled about
      // that point (`transform-origin: 50% var(--nmb-edge)`), so a drop fitted
      // to a small perch (`spot.fit`, eased to 0.75) moved the corner 19.7px
      // while its seat stayed on a card that never moved (CI, 2026-12-12).
      const fst = getComputedStyle(face);
      const [ox, oy] = fst.transformOrigin.split(' ').map(parseFloat);
      const sc = Number.parseFloat(fst.scale) || 1;
      const el = nmb.glue ? nmb.glue.el : card;
      const c = el.isConnected ? el.getBoundingClientRect() : null;
      const op = Math.min(Number(getComputedStyle(buddy).opacity), Number(getComputedStyle(buddy.querySelector('.nm-buddy-char')).opacity));
      window.__trace.push({ t: Math.round(t), x: b.left + ox * sc, y: b.top + oy * sc, cx: c ? c.left : null, cy: c ? c.top : null, op, pose: buddy.dataset.pose, gid: nmb.glue ? (nmb.glue.el.dataset.gid || (nmb.glue.el.dataset.gid = String(Math.random()).slice(2, 7))) : '', held: !!nmb.glue?.held, anim: !!(nmb.anim && nmb.anim.playState === 'running'), glued: !!nmb.glue, lost: !!nmb.glue?.lost, poof: buddy.classList.contains('nmb-poofing') });
    };
    requestAnimationFrame(loop);
  });
  if (process.env.OLD === '1') await page.evaluate(() => { window.nameMarkBuddyPanelMoving = () => false; });
  // The transform case: the card slides 160px down over 2.4s and back over
  // 0.6s, as a panel eased open or lifted would.
  await page.evaluate(() => {
    const card = document.querySelector('[data-probe-card]');
    card.style.transition = 'transform 2.4s ease-in-out';
    card.style.transform = 'translateY(160px)';
  });
  await page.waitForTimeout(2700);
  await page.evaluate(() => {
    const card = document.querySelector('[data-probe-card]');
    card.style.transition = 'transform 0.6s ease-in';
    card.style.transform = '';
  });
  await page.waitForTimeout(900);
  await page.evaluate(() => { document.querySelector('[data-probe-card]').style.transition = ''; });
  const transformEnd = await page.evaluate(() => Math.round(performance.now()));
  await page.mouse.move(700, 600);
  for (let i = 0; i < 8; i += 1) { await page.mouse.wheel(0, 40); await page.waitForTimeout(40); }
  await page.waitForTimeout(500);
  if (SHOT) await page.screenshot({ path: `${SHOT}-1.png` });
  for (let i = 0; i < 8; i += 1) { await page.mouse.wheel(0, -40); await page.waitForTimeout(40); }
  await page.waitForTimeout(800);
  // Away and back: the card scrolled out of sight for 700ms and back. It
  // leaves with its panel and is still there, having moved nowhere.
  const awayFrom = await page.evaluate(() => window.__moves.length);
  for (let i = 0; i < 6; i += 1) { await page.mouse.wheel(0, 120); await page.waitForTimeout(30); }
  await page.waitForTimeout(700);
  // Whether it should be out of sight, from the boxes themselves (a short
  // page may not scroll it away at all): the figure wholly past what clips
  // it. Riding, the band lives in the area's content at its scroll height
  // (avatars-ride.js, `nameMarkBuddyLodge`), so the clip is the area's box;
  // under <html> it is the band's own, and either is cut by the window.
  const away = await page.evaluate(() => {
    const f = document.querySelector('#nm-buddy .nm-buddy-face').getBoundingClientRect();
    const band = document.getElementById('nm-buddy-band');
    const b = (band.parentNode === document.documentElement ? band : band.parentNode).getBoundingClientRect();
    const top = Math.max(0, b.top); const bottom = Math.min(innerHeight, b.bottom);
    return { outOfSight: !!nmb.outOfSight, riding: !!nmb.ride, shouldBeOut: !!nmb.ride && (f.bottom <= top || f.top >= bottom) };
  });
  // The list drawn again while it is away, its row back with a state class on it (CI, aa33d0ed86: taken for gone, the
  // companion dissolved to another perch): still its card.
  await page.evaluate(() => {
    const was = nmb.glue?.el;
    const id = was?.dataset.id;
    const list = document.getElementById('entry-list');
    if (!id || !list?.contains(was)) return;
    const seen = new MutationObserver(() => {
      const row = list.querySelector(`:scope > li[data-id="${id}"]`);
      if (!row || row === was) return;
      row.classList.add('sweep-state');
      window.__redrawn = true;
      seen.disconnect();
    });
    seen.observe(list, { childList: true });
    renderEntries();
  });
  await page.waitForTimeout(600);
  for (let i = 0; i < 6; i += 1) { await page.mouse.wheel(0, -120); await page.waitForTimeout(30); }
  await page.waitForTimeout(2500);
  const awayBack = await page.evaluate((n) => ({ moves: window.__moves.length - n, outOfSight: !!nmb.outOfSight, riding: !!(nmb.ride && nmb.glue), redrawn: !!window.__redrawn }), awayFrom);
  // A long scroll that takes the card out of sight and leaves it there: it
  // stays with its panel and is not re-placed while nobody sees it (INBOX 1673,
  // `nameMarkBuddyBeat`: "owed, and looked at when it is seen"; a move to a perch
  // in sight on its own beat was a start nobody saw), so it makes no move of its own.
  for (let i = 0; i < 12; i += 1) { await page.mouse.wheel(0, 120); await page.waitForTimeout(30); }
  await page.waitForTimeout(5500);
  const gone = await page.evaluate((n) => ({ moves: window.__moves.length - n, outOfSight: !!nmb.outOfSight }), awayFrom);
  if (SHOT) await page.screenshot({ path: `${SHOT}-2.png` });
  const trace = await page.evaluate(() => { window.__stop = true; return window.__trace; });
  const moves = await page.evaluate(() => window.__moves);
  if (process.env.DEBUG_ANIM) console.log('cost', JSON.stringify(await page.evaluate(() => window.__cost)));
  if (process.env.DEBUG_ANIM) console.log('anims', JSON.stringify(await page.evaluate(() => window.__anims)));
  console.log('moves', JSON.stringify(moves.map((m) => ({ ...m, t: m.t - 0 }))).slice(0, 3000));
  fs.writeFileSync(OUT, JSON.stringify({ setup, trace }));
  // Analysis: a jump is a frame's move beyond what its card moved in the
  // same frame (glued), or any frame's move (not glued); glue error is the
  // companion's offset from its card against the offset it started with,
  // over the frames before its first move of its own.
  let maxJump = 0; let jumpAt = 0; let maxGlue = 0; let glueFrames = 0; let minOp = 1; let heldFrames = 0; let tfGlue = 0; let poofSpan = null;
  let bases = { [trace[0].gid]: { dx: trace[0].x - trace[0].cx, dy: trace[0].y - trace[0].cy } };
  let nextMove = 0;
  for (let i = 1; i < trace.length; i += 1) {
    const a = trace[i - 1]; const b = trace[i];
    // A move of its own (a step aside, a new perch) gives it a new offset
    // from whatever it is on: measured afresh from there.
    while (nextMove < moves.length && b.t >= moves[nextMove].t) { bases = {}; nextMove += 1; }
    if (!b.anim && !b.held && b.cy !== null && !bases[b.gid]) bases[b.gid] = { dx: b.x - b.cx, dy: b.y - b.cy };
    const base = bases[b.gid] || { dx: b.x - b.cx, dy: b.y - b.cy };
    const withCard = b.gid === a.gid && b.glued && !b.held && !b.lost && a.glued && !a.held && b.cy !== null && a.cy !== null;
    const riding = b.gid === a.gid && b.glued && a.glued && b.cy !== null && a.cy !== null && (b.held || a.held);
    const j = withCard ? Math.hypot((b.x - a.x) - (b.cx - a.cx), (b.y - a.y) - (b.cy - a.cy))
      : riding ? Math.max(0, Math.hypot(b.x - a.x, b.y - a.y) - Math.hypot(b.cx - a.cx, b.cy - a.cy)) : Math.hypot(b.x - a.x, b.y - a.y);
    // A poof (a jump it has to make: out of sight, or too far to walk) is
    // a dissolve and not a move; timed below instead.
    if (b.poof || a.poof) {
      if (b.poof) { poofSpan = poofSpan || [b.t, b.t]; poofSpan[1] = b.t; }
      continue;
    }
    // Per frame's worth of time: a frame the browser dropped (a loaded
    // machine) is not a jump in the motion, and 45px is a speed, 2700px/s.
    const dt = b.t - a.t;
    const step = dt > 20 ? j * (16.7 / dt) : j;
    if (step > maxJump) { maxJump = step; jumpAt = i; }
    minOp = Math.min(minOp, b.op);
    if (b.held) heldFrames += 1;
    if (withCard && !(b.anim)) {
      maxGlue = Math.max(maxGlue, Math.hypot(b.x - b.cx - base.dx, b.y - b.cy - base.dy));
      if (b.t < transformEnd) tfGlue = Math.max(tfGlue, Math.hypot(b.x - b.cx - base.dx, b.y - b.cy - base.dy));
      glueFrames += 1;
    }
  }
  const summary = { frames: trace.length, maxJumpPx: +maxJump.toFixed(1), jumpFrames: [trace[jumpAt - 1], trace[jumpAt]], glueErrorPx: +maxGlue.toFixed(1), transformGlueErrorPx: +tfGlue.toFixed(1), glueFrames, heldFrames, minOpacity: minOp, moves: moves.length, poofMs: poofSpan ? poofSpan[1] - poofSpan[0] : 0, away, awayBack, gone, end: trace[trace.length - 1] };
  fs.writeFileSync(OUT, JSON.stringify({ setup, summary, moves, trace }));
  console.log(JSON.stringify(summary));
  await browser.close();
  // Riding (a ScrollTimeline): out of sight with its panel, still there
  // when it comes back, and left alone (no move) while it stays out of sight.
  const rideBad = !awayBack.redrawn || !awayBack.riding || away.riding && (away.outOfSight !== away.shouldBeOut || awayBack.moves !== 0 || awayBack.outOfSight || (away.shouldBeOut && awayBack.riding && (!gone.outOfSight || gone.moves !== 0)));
  const bad = summary.poofMs > 420 || summary.glueErrorPx > 2 || summary.maxJumpPx > 45 || summary.minOpacity < 1 || rideBad;
  console.log(bad ? 'FAIL' : 'PASS');
  process.exitCode = bad ? 1 : 0;
})();
