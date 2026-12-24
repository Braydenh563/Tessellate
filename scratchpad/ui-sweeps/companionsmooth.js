// INBOX 426 (round 2, item 2): does the companion trail its panel by a frame
// under real smooth scrolling? A reading of getBoundingClientRect cannot say:
// it is the main thread's view, and a smooth or threaded scroll is drawn by
// the compositor before the main thread hears of it. So this reads the
// composited frames themselves (CDP screencast), with the card outlined in
// magenta and the companion in green, and measures, frame by frame, the
// gap between the card's top edge and the companion's box. Glued, the gap
// never changes; a frame behind, it changes by that frame's scroll.
// Three scrolls, each with the main thread kept busy 12ms a frame (a heavy
// page): 8 to 16px wheel steps every frame, a programmatic smooth scroll
// (`scrollTo({behavior: "smooth"})`), and a long fast wheel flick.
// Env: W and H (the window, 1440 by 900), SMOOTH_TRACE=1 (a Chrome trace beside the log, and a summary of compositeFailed bits and main-thread scrolls, L-general-173), THROTTLE (CDP CPU rate, 4 to 6 reproduces a slow runner), SMOOTH_ARGS (extra Chromium flags, space separated), TAB (notes), CARD (#entry-list > li, the note cards; the sidebar category rows are li too), BUSY (12, ms a frame), OUT (json).
// Exits 1 when more than a tenth of a phase's frames have the gap off its
// usual value by more than 1px. Measured: riding the scroll in a
// ScrollTimeline, 2 to 6% off, each a single frame at a gesture's start
// or turn (6 to 13 off frames a run on Chrome 159, red on about 40% of CI
// runs, L-general-173); riding in the area's own content, as now, the
// browser scrolls it with the card; the script follow before both, 14% of
// wheel frames, 59% of smooth-scroll frames and every flick frame, by up
// to 262px.
const fs = require('fs');
const os = require('os');
const { boot } = require('./lib.js');
//: Beside CI's sweep logs (SWEEP_LOGS, uploaded as an artifact), so a failure there can be read frame by frame.
const OUT = process.env.OUT || `${process.env.SWEEP_LOGS || os.tmpdir()}/companion-smooth.json`;
const BUSY = Number(process.env.BUSY || 12);
(async () => {
  const { browser, page } = await boot({ daytime: true, viewport: { width: Number(process.env.W || 1440), height: Number(process.env.H || 900) }, ...(process.env.SMOOTH_ARGS ? { args: process.env.SMOOTH_ARGS.split(' ') } : {}) });
  const decoder = await page.context().newPage();
  await decoder.setContent('<canvas id="c"></canvas>');
  const have = await page.evaluate(async () => (await apiJson('/entries?limit=50')).length || 0).catch(() => -1);
  if (have >= 0 && have < 14) {
    await page.evaluate(async (n) => {
      for (let i = 0; i < n; i += 1) await apiJson('/entries', { method: 'POST', body: JSON.stringify({ content: `Smooth probe note ${i}. A line of words so the card has a body to it, and a second sentence for height.` }) });
    }, 16 - have);
    // The app polls for changes made elsewhere and re-renders the list when it finds them (/entries/changes, about
    // every 10s): notes this run just made would replace the stamped card mid-measure on a fresh data dir. Load the
    // page again, so it has them from the start and there is nothing for the poll to find.
    await page.reload({ waitUntil: 'domcontentloaded' });
    await page.waitForTimeout(800);
    if (await page.isVisible('#lock-password')) { await page.fill('#lock-password', 'testpassword123'); await page.click('#lock-submit'); }
    await page.waitForFunction(() => typeof revealTab === 'function' && typeof ensureModule === 'function', null, { timeout: 20000 });
    await page.waitForTimeout(1500);
  }
  await page.evaluate(async () => { await ensureModule('settingsControls'); const b = $('avatar-buddy'); b.value = 'me'; b.dispatchEvent(new Event('change', { bubbles: true })); });
  await page.evaluate(() => localStorage.removeItem('nm-buddy-spots'));
  await page.evaluate((t) => revealTab(t), process.env.TAB || 'notes');
  await page.waitForTimeout(3000);
  // Freshly made probe notes are filed and the list re-renders after the first wait; a card tagged before that
  // is a detached node (run 1 of 2 died on `[data-probe-card]` being null). Wait for the list to be still.
  await page.evaluate((sel) => new Promise((done) => {
    const list = document.querySelector(sel.split(' ')[0]) || document.body;
    let quiet = setTimeout(finish, 1500);
    const cap = setTimeout(finish, 9000);
    const watch = new MutationObserver(() => { clearTimeout(quiet); quiet = setTimeout(finish, 1500); });
    watch.observe(list, { childList: true, subtree: true });
    function finish() { watch.disconnect(); clearTimeout(quiet); clearTimeout(cap); done(); }
  }), process.env.CARD || '#entry-list li[data-id]');
  //: Started before the companion is placed, so the trace holds the ride's own animations being made (their compositeFailed bits).
  const TRACE = process.env.SMOOTH_TRACE ? OUT.replace(/\.json$/, '-trace.json') : '';
  if (TRACE) await browser.startTracing(page, { path: TRACE, categories: ['devtools.timeline', 'disabled-by-default-devtools.timeline', 'cc', 'blink.animations'] });
  const setup = await page.evaluate((sel) => {
    const card = [...document.querySelectorAll(sel)].find((el) => { const r = el.getBoundingClientRect(); return r.width > 200 && r.top > 300 && r.top < 560; });
    if (!card) return { error: 'no card' };
    card.dataset.probeCard = '1';
    const r = card.getBoundingClientRect();
    const buddy = document.getElementById('nm-buddy');
    nameMarkBuddyIndexReset();
    // Along the card until it rides: a drop over the words of the card above steps aside (CI, 2026-12-23: it went to the
    // status bar, and the flicks were measured against a companion that rode nothing).
    for (let dx = 360; dx < r.width - 80 && !nmb.ride; dx += 90) {
      nameMarkBuddyMoveTo(buddy, nameMarkBuddyDrop(Math.round(r.left + dx), Math.round(r.top - 74)), true);
    }
    if (!nmb.ride) return { error: 'nowhere along the card to ride' };
    card.style.outline = '3px solid rgb(255, 0, 255)';
    card.style.outlineOffset = '0px';
    buddy.style.outline = '3px solid rgb(0, 255, 0)';
    // Nothing else on its own schedule while this measures.
    nmb.pinned = false;
    clearTimeout(nmb.timer);
    return { x: nmb.x, y: nmb.y, cardTop: r.top, riding: !!nmb.ride, glued: !!nmb.glue };
  }, process.env.CARD || '#entry-list > li');
  console.log('setup', JSON.stringify(setup));
  if (setup.error) { await browser.close(); process.exitCode = 1; return; }
  const cdp = await page.context().newCDPSession(page);
  const frames = [];
  cdp.on('Page.screencastFrame', async (f) => {
    frames.push({ t: f.metadata.timestamp, data: f.data, phase: current });
    cdp.send('Page.screencastFrameAck', { sessionId: f.sessionId }).catch(() => {});
  });
  let current = 'still';
  await page.evaluate((ms) => {
    window.__busy = true;
    const spin = () => { const t = performance.now(); while (performance.now() - t < ms) { /* a heavy page */ } if (window.__busy) requestAnimationFrame(spin); };
    requestAnimationFrame(spin);
  }, BUSY);
  //: What the page did around each frame (the log below reads it on a run with off frames): each write to the
  //: companion's own transform (a script move: `nameMarkBuddyPut`, a catch-up) and, once a frame, whether it rides the
  //: scroll, the area's scrollTop and the ride's play state. Times are the screencast's (epoch seconds).
  await page.evaluate(() => {
    const buddy = document.getElementById('nm-buddy');
    const at = () => +((performance.timeOrigin + performance.now()) / 1000).toFixed(4);
    const trace = (window.__smoothTrace = []);
    new MutationObserver((ms) => { for (const m of ms) trace.push({ t: at(), put: m.target.id || m.target.className, v: m.target.style.transform }); })
      .observe(buddy, { attributes: true, attributeFilter: ['style'] });
    const tick = () => {
      const r = nmb.ride;
      trace.push({ t: at(), ride: !!r, st: r ? Math.round(r.el.scrollTop * 10) / 10 : null, band: nmb.band?.parentNode?.id || nmb.band?.parentNode?.className || null, anims: buddy.getAnimations().length });
      if (window.__busy) requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);
  });
  if (process.env.THROTTLE) await cdp.send('Emulation.setCPUThrottlingRate', { rate: Number(process.env.THROTTLE) });
  await cdp.send('Page.startScreencast', { format: 'png', everyNthFrame: 1 });
  await page.waitForTimeout(400);
  await page.mouse.move(700, 600);
  //: The companion's own moves at each phase's start and end (CI run 15961171832: it walked 11 to 13px a frame
  //: mid-wheel and ended 100px off the card; a step-aside from the top bar under its face, behind the clip line):
  //: a count that grows names the decision (`nmb.moveWhy`), and a FAIL with none is the ride itself.
  const marks = [];
  const mark = async (at) => marks.push([at, ...(await page.evaluate(() => [nmb.moves || 0, nmb.moveWhy || '', Math.round(nmb.x), Math.round(nmb.y), !!nmb.ride, (nmb.faceBoxes?.boxes || []).map((b) => [Math.round(b.left), Math.round(b.top), Math.round(b.bottom)])]))]);
  await mark('start');
  current = 'wheel';
  for (let i = 0; i < 40; i += 1) { await page.mouse.wheel(0, 8 + (i % 9)); await page.waitForTimeout(16); }
  for (let i = 0; i < 40; i += 1) { await page.mouse.wheel(0, -(8 + (i % 9))); await page.waitForTimeout(16); }
  await page.waitForTimeout(300);
  await mark('wheel');
  current = 'smooth';
  for (let rep = 0; rep < 3; rep += 1) {
    await page.evaluate(() => { const c = document.querySelector('[data-probe-card]'); let s = c.parentElement; while (s && !(s.scrollHeight > s.clientHeight + 1 && /(auto|scroll)/.test(getComputedStyle(s).overflowY))) s = s.parentElement; (s || document.scrollingElement).scrollBy({ top: 260, behavior: 'smooth' }); });
    await page.waitForTimeout(900);
    await page.evaluate(() => { const c = document.querySelector('[data-probe-card]'); let s = c.parentElement; while (s && !(s.scrollHeight > s.clientHeight + 1 && /(auto|scroll)/.test(getComputedStyle(s).overflowY))) s = s.parentElement; (s || document.scrollingElement).scrollBy({ top: -260, behavior: 'smooth' }); });
    await page.waitForTimeout(900);
  }
  await mark('smooth');
  current = 'flick';
  //: Three flicks: one is twelve ticks, which a busy screencast painted as two moved frames, under the three this asks for.
  for (let rep = 0; rep < 3; rep += 1) {
    for (const dy of [40, -40]) for (let i = 0; i < 6; i += 1) { await page.mouse.wheel(0, dy); await page.waitForTimeout(16); }
    await page.waitForTimeout(150);
  }
  await page.waitForTimeout(400);
  await cdp.send('Page.stopScreencast');
  await mark('flick');
  await page.evaluate(() => { window.__busy = false; });
  const trace = await page.evaluate(() => window.__smoothTrace || []);
  if (TRACE) {
    await browser.stopTracing();
    //: What the compositor said about the ride: every nonzero compositeFailed bit on an animation event, scroll
    //: events the main thread handled, and frames it dropped.
    const ev = JSON.parse(fs.readFileSync(TRACE, 'utf8')).traceEvents || [];
    const count = (f) => ev.filter(f).length;
    const reasons = {};
    for (const e of ev) { const a = e.args?.data || e.args || {}; const c = a.compositeFailed ?? a.compositeFailedReasons ?? a.failureReasons; if (c) reasons[JSON.stringify(c)] = (reasons[JSON.stringify(c)] || 0) + 1; }
    console.log('trace', JSON.stringify({ events: ev.length, compositeFailed: reasons, animations: count((e) => e.name === 'Animation' && e.ph === 'b'), scrollEvents: count((e) => /scroll/i.test(e.name || '')), dropped: count((e) => /Dropped|Missed/.test(e.name || '')), file: TRACE }));
  }
  // Decode each frame and find the card's top edge and the companion's
  // bottom edge: the first and last rows with a run of their colour.
  const out = [];
  for (const f of frames) {
    const m = await decoder.evaluate(async (b64) => {
      const img = new Image();
      img.src = `data:image/png;base64,${b64}`;
      await img.decode();
      const c = document.getElementById('c');
      c.width = img.width; c.height = img.height;
      const ctx = c.getContext('2d', { willReadFrequently: true });
      ctx.drawImage(img, 0, 0);
      const d = ctx.getImageData(0, 0, img.width, img.height).data;
      let cardTop = -1; let cardBottom = -1; let buddyBottom = -1; let buddyTop = -1;
      for (let y = 0; y < img.height; y += 1) {
        let mag = 0; let grn = 0;
        for (let x = 0; x < img.width; x += 1) {
          const i = (y * img.width + x) * 4;
          const r = d[i]; const g = d[i + 1]; const b = d[i + 2];
          if (r > 230 && g < 40 && b > 230) mag += 1;
          else if (r < 40 && g > 230 && b < 40) grn += 1;
        }
        if (mag > 40) { if (cardTop < 0) cardTop = y; cardBottom = y; }
        if (grn > 30) { if (buddyTop < 0) buddyTop = y; buddyBottom = y; }
      }
      return { cardTop, cardBottom, buddyTop, buddyBottom, w: img.width };
    }, f.data);
    out.push({ phase: f.phase, t: f.t, ...m, gap: m.cardTop >= 0 && m.buddyBottom >= 0 ? m.cardTop - m.buddyBottom : null });
  }
  const phases = {};
  for (const p of ['wheel', 'smooth', 'flick']) {
    const all = out.filter((o) => o.phase === p);
    // Only frames where both edges are in sight and the companion's box is
    // whole (its top edge is not the band's clip).
    // A card whose top edge is under the sticky toolbar reads its bottom edge as its top (a card shorter than
    // the whole one): not a frame this can measure, so it is left out, like a clipped companion.
    // The whole card's height is the commonest among frames that show the card: counted over every frame, a wheel
    // phase with more frames of the card out of sight (-1 to -1, height 0) took 0 and measured nothing (offShare null,
    // 3 of 12 local throttled runs, L-general-173).
    const height = Number(Object.entries(all.filter((o) => o.cardTop >= 0).reduce((m, o) => { const h = o.cardBottom - o.cardTop; m[h] = (m[h] || 0) + 1; return m; }, {})).sort((x, y) => y[1] - x[1])[0]?.[0]);
    const rows = all.filter((o) => o.gap !== null && o.buddyBottom - o.buddyTop > 80 && Math.abs(o.cardBottom - o.cardTop - height) <= 2);
    const gaps = rows.map((o) => o.gap);
    const moved = rows.filter((o, i) => i && o.cardTop !== rows[i - 1].cardTop).length;
    const counts = {};
    for (const g of gaps) counts[g] = (counts[g] || 0) + 1;
    const mode = Number(Object.entries(counts).sort((a, b) => b[1] - a[1])[0]?.[0]);
    const off = gaps.filter((g) => Math.abs(g - mode) > 1).length;
    phases[p] = { frames: all.length, measured: rows.length, framesWhereCardMoved: moved, gap: mode, framesOff: off, offShare: gaps.length ? +(off / gaps.length).toFixed(3) : null, gapMin: Math.min(...gaps), gapMax: Math.max(...gaps) };
  }
  // SHOTS=<dir>: the screencast frames where the gap is off its usual value, as PNGs, to look at.
  if (process.env.SHOTS) {
    out.forEach((o, i) => { if (o.phase === 'flick' && o.gap !== null && o.gap !== phases.flick.gap) fs.writeFileSync(`${process.env.SHOTS}/off-${i}.png`, Buffer.from(frames[i].data, 'base64')); });
  }
  fs.writeFileSync(OUT, JSON.stringify({ setup, phases, frames: out }, null, 1));
  console.log(JSON.stringify(phases));
  console.log('moves', JSON.stringify(marks));
  await browser.close();
  const bad = Object.values(phases).some((p) => p.offShare === null || p.offShare > 0.1 || p.framesWhereCardMoved < 3);
  //: Which frames were off, on every run with any (CI fails at 7 or 8 of about 70 and passes at 2 or 3; locally none):
  //: their place in the phase and the card's and the companion's moves into them, so the log says whether they sit
  //: at a gesture's start or turn or mid-scroll, and which of the two moved a frame early or late.
  if (Object.values(phases).some((p) => p.framesOff)) {
    for (const p of ['wheel', 'smooth', 'flick']) {
      const rows = out.filter((o) => o.phase === p && o.gap !== null && o.buddyBottom - o.buddyTop > 80);
      const t0 = rows[0]?.t || 0;
      const off = rows.map((o, i) => ({ i, ms: Math.round((o.t - t0) * 1000), gap: o.gap, step: i ? o.cardTop - rows[i - 1].cardTop : 0, bstep: i ? o.buddyBottom - rows[i - 1].buddyBottom : 0 })).filter((o) => Math.abs(o.gap - phases[p].gap) > 1);
      if (off.length) console.log('off', p, JSON.stringify(off));
      //: The page's own record within 40ms before each off frame: a `put` there is a script move.
      for (const o of off) {
        const ft = rows[o.i].t;
        const near = trace.filter((e) => e.t > ft - 0.04 && e.t <= ft + 0.005).map((e) => ({ ...e, t: Math.round((e.t - ft) * 1000) }));
        console.log('  near', p, o.i, JSON.stringify(near));
      }
    }
  }
  console.log(bad ? 'FAIL' : 'PASS');
  process.exitCode = bad ? 1 : 0;
})();
