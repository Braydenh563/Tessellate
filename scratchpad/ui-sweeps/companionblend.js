// Acts and walks end without a snap (INBOX 497, the owner: "make the atlas
// behaviour more smooth and less sudden beginning and stopping of actions").
// Starts an act on Atlas, cuts it off part way (the next act, or none), and
// samples every animation frame the screen box of each moving part under
// #nm-buddy (the arms, the character, the lower layers); reports the fastest
// any part moved (px per ms, so a slow frame is not a jump) from the act
// coming off until 300ms later, against the fastest while it ran. A cut that
// snaps moves a part further in one frame than the act ever does.
// Env: BASE, LOOK (feminine), OWN (a kind, "human": a generated companion in Atlas's place), ACTS (wave,hop,stretch,scratch,yawn),
// AT (fraction of the act, 0.4), WRITTEN=1 (the page written to just before each cut). Exits 1 when the cut moves faster than
// 1.5 times the act's own fastest, plus 0.05px/ms.
// The arm's `atl-arm-probe` is an empty group the rig reads the CSS pose
// off; it is never drawn, and its box jumps the frame the act's rule goes
// (18px at a cut), so it is not a part. Measured under CPU load: the old red
// was that probe, not the drawn arm.
// After the five listed acts, CUTS (default 0; 50 is the pin, open: LEDGER L-ui-modernisation-241) more cuts run: act and phase from
// a seeded generator (SEED, 1), each held to the same rule, at 20 to 95 percent
// of the act (before that the arm has not started: the act's own fastest is
// about 0 and the rule has nothing to compare with).
// Measured (2026-10-04, feminine): before the fix the cut jumped 7 to 22px
// in a frame against 2 to 4px a frame while the act ran.
const { boot } = require('./lib.js');
(async () => {
  const { browser, page } = await boot({ viewport: { width: 1440, height: 900 } });
  await page.evaluate(async ([look, own]) => {
    localStorage.setItem('atlas-look', look);
    if (own) { await ensureModule('characters'); setOwnNameMarkStyle({ kind: own }); }
    const b = $('avatar-buddy'); b.value = own ? 'me' : 'atlas'; b.dispatchEvent(new Event('change', { bubbles: true }));
    if (own) syncNameMarkBuddy();
  }, [process.env.LOOK || 'feminine', process.env.OWN || '']);
  await page.waitForTimeout(3000);
  await page.evaluate(() => {
    clearTimeout(nmb.timer);
    const buddy = document.getElementById('nm-buddy');
    nameMarkBuddyRide(null, 700, 420);
    nameMarkBuddyMoveTo(buddy, { kind: 'card', pose: 'stand', legs: '', x: 700, y: 420 }, true);
    // Nothing of its own moves it while this measures: pinned, its check, beat and content look return early. The
    // companion's code is wrapped (`window.AvatarKit`), so stubs on window (this setup's old way) no longer reached
    // its own calls, and a placement walk ran under the acts on a notebook with notes.
    nmb.pinned = true;
  });
  await page.waitForTimeout(800);
  // The figure must be at rest before each act is measured: a walk still going (the placement above under load, or a
  // re-place that follows an earlier act) ramps its own speed, and a hop cut inside it read 0.55 to 0.92 px/ms against a
  // run of 0.1 in 7 of 8 wave-then-hop runs. Wait for the box to hold still for 10 frames and no walk class.
  const still = () => page.evaluate(() => new Promise((done) => {
    const b = document.getElementById('nm-buddy'); let last = ''; let n = 0;
    const f = () => { const r = b.getBoundingClientRect(); const k = `${r.left.toFixed(1)},${r.top.toFixed(1)}`; n = k === last && !b.classList.contains('nmb-walking') ? n + 1 : 0; last = k; if (n >= 10) done(); else requestAnimationFrame(f); };
    requestAnimationFrame(f);
  }));
  await still();
  let bad = 0;
  const at = Number(process.env.AT || 0.4);
  const cuts = (process.env.ACTS || 'wave,hop,stretch,scratch,yawn').split(',').map((a) => [a, at]);
  let seed = Number(process.env.SEED || 1) >>> 0;
  const rand = () => { seed = (seed + 0x6D2B79F5) >>> 0; let t = seed; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
  const pool = (process.env.ACTS || 'wave,hop,stretch,scratch,yawn').split(',');
  for (let i = 0; i < Number(process.env.CUTS ?? 0); i++) cuts.push([pool[Math.floor(rand() * pool.length)], +(0.2 + rand() * 0.75).toFixed(2)]);
  for (const [act, atPhase] of cuts) {
    await still();
    await page.evaluate(([px, written, late]) => { window.__inject = px; window.__written = written; window.__late = late; }, [Number(process.env.INJECT || 0), process.env.WRITTEN === '1', Number(process.env.LATE || 0)]);
    const r = await page.evaluate(([act, at]) => new Promise((done) => {
      const buddy = document.getElementById('nm-buddy');
      const list = () => [...buddy.querySelectorAll('.nmb-arm:not(.atl-arm-probe), .nm-buddy-char, .atl-lw-lower, .atl-layer-body, .nmb-leg')];
      let parts = list();
      //: A generated figure's arms and legs are swapped for others as an act starts: the parts are found again then, and that frame is no move.
      const read = () => { if (parts.some((el) => !el.isConnected)) parts = list(); return parts.map((el) => { const b = el.getBoundingClientRect(); return [b.left, b.top, b.width, b.height, el]; }); };
      let who = ''; let whoMax = 0; let whoRun = ''; const startAt = performance.now();
      const jump = (a, b) => { let m = 0; a.forEach((x, i) => x[4] === b[i]?.[4] && x[2] && b[i][2] && x.slice(0, 4).forEach((v, k) => { const d = Math.abs(v - b[i][k]); if (d > m) { m = d; who = `${parts[i].getAttribute('class')} ${['x', 'y', 'w', 'h'][k]} ${v.toFixed(1)}>${b[i][k].toFixed(1)}`; } })); return m; };
      nameMarkBuddyAct(act);
      const ms = (NAME_MARK_BUDDY_ACTS[act] || { ms: 1500 }).ms;
      const cutAt = performance.now() + ms * at;
      // (cutAt and frame times share the performance.now() clock: rAF's timestamp is on it.)
      let last = read();
      let lastAt = performance.now();
      let run = 0;
      let cut = 0;
      let after = 0;
      let frames = 0;
      const step = (ts) => {
        // The frame's own time: under load a callback runs late, and performance.now() then
        // stretches or squeezes the gap a step is divided by (a step of 3 degrees over 4ms read twice as fast).
        const now = ts || performance.now();
        if (!cut && now >= cutAt) {
          cut = now;
          // Ended after this frame's layout, as the app ends an act (`nmb.afterClean`): called from the frame callback
          // instead, a page write in the 100ms before it made the hand-over skip its ease (`nmb.written`) and the hop
          // read 20px in one frame (CI, 2026-12-26). WRITTEN=1 stamps such a write before every cut.
          if (window.__written) nmb.pageAt = performance.now();
          // LATE=<ms>: the hand-over that many ms after the cut, to show a late one is not read as a jump.
          const handOver = (fn) => (window.__late ? setTimeout(() => nmb.afterLayout(fn), window.__late) : nmb.afterLayout(fn));
          handOver(() => {
            // The boxes read here are drawn at this frame's time. When the callback lands a frame or more after the
            // cut (a busy runner), the act has run on all the while: its own 7.5px over 44ms was read as one 16ms frame.
            const shownAt = document.timeline.currentTime ?? now;
            nameMarkBuddyAct('');
            const next = read();
            // INJECT=<px>: a one-frame snap of the right arm on the first frame after the cut, to show the check can fail.
            const inj = Number(window.__inject || 0);
            if (inj) { const a = buddy.querySelector('.nmb-arm-r.atl-rigged'); a.style.translate = `0 ${inj}px`; requestAnimationFrame(() => { a.style.translate = ''; }); }
            const next2 = inj ? read() : next;
            const j0 = jump(last, next2) / Math.max(8, shownAt - lastAt);
            if (j0 > after) whoMax = 'cutframe ' + who;
            after = Math.max(after, j0);
            last = next2;
            lastAt = shownAt;
            requestAnimationFrame(step);
          });
          return;
        }
        const next = read();
        const d = jump(last, next) / Math.max(8, now - lastAt);
        if (cut) { if (d > after) whoMax = who; after = Math.max(after, d); } else if (d > run) { run = d; whoRun = `${who} at ${Math.round(now - startAt)}ms`; }
        last = next;
        lastAt = now;
        frames += 1;
        if (cut && now - cut > 300) { done({ act, run: +run.toFixed(3), cut: +after.toFixed(3), frames, who: whoMax, whoRun }); return; }
        requestAnimationFrame(step);
      };
      requestAnimationFrame(step);
    }), [act, atPhase]);
    const ok = r.cut <= r.run * 1.5 + 0.05;
    if (!ok) bad += 1;
    console.log(ok ? 'ok ' : 'BAD', atPhase, JSON.stringify(r));
    await page.waitForTimeout(500);
  }
  console.log(bad ? `FAIL ${bad}` : 'PASS');
  await browser.close();
  process.exitCode = bad ? 1 : 0;
})();
