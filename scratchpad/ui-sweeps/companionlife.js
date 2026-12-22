// INBOX 426 x, life: the companion's face changes with what happens and
// comes back, a swap is cheap, and it waves when you come back after a
// long idle. Env: KIND (me), SCRATCH (a shot of its faces). Exits 1 when a
// hello, a saved note, an error, thinking, being away or a drift leaves the
// face unchanged, a face does not come back, a swap to an event face
// (drawn ahead in idle time) takes over 4ms, or coming back does not wave.
const { boot } = require('./lib.js');
(async () => {
  const { browser, page } = await boot({ timerFns: true, daytime: true, viewport: { width: 1440, height: 900 } });
  await page.evaluate(async (k) => { await ensureModule('settingsControls'); const b = $('avatar-buddy'); b.value = k; b.dispatchEvent(new Event('change', { bubbles: true })); }, process.env.KIND || 'me');
  await page.evaluate(() => revealTab('notes'));
  await page.waitForTimeout(3500);
  const fails = [];
  const expr = () => page.evaluate(() => document.getElementById('nm-buddy').dataset.expr || '');
  // The resting face is the mood's own now (a seed's base), not an empty one.
  const base = await expr();
  // A hello.
  const face = await page.evaluate(() => { const r = document.querySelector('#nm-buddy .nm-buddy-face').getBoundingClientRect(); return [r.left + 32, r.top + 30]; });
  // Every face from the press on, as it is set. The hello comes in the first clean frame after the press (79 to 187ms at
  // 4x to 8x CPU), so a read at a fixed 200ms missed it on a slow runner (CI, aa33d0ed86); the click's own answer waits
  // 280ms for a second click, and a boop's face goes over it.
  await page.evaluate(() => {
    const b = document.getElementById('nm-buddy');
    window.__faces = [];
    new MutationObserver(() => { const e = b.dataset.expr || ''; if (e !== window.__faces.at(-1)) window.__faces.push(e); }).observe(b, { attributes: true, attributeFilter: ['data-expr'] });
  });
  await page.mouse.click(face[0], face[1]);
  await page.waitForFunction(() => window.__faces.length > 0, null, { timeout: 3000 }).catch(() => {});
  const hello = await page.evaluate(() => window.__faces[0] || '');
  await page.waitForFunction(() => !!nmb.exprTimer, null, { timeout: 3000 }).catch(() => {});
  await page.waitForTimeout(400);
  // Until the face has wound down (a big face comes down through a smaller one, 1.8s then 2.4s: nameMarkBuddyExpress).
  const settled = () => page.waitForFunction(() => !nmb.exprTimer, null, { timeout: 9000 });
  await settled();
  const back = await expr();
  if (hello !== 'happy' || (back !== base && back !== 'calm')) fails.push(`hello: ${hello} then ${back}`);
  // Cues: a saved note, an error, thinking.
  const cue = async (c, from, wait) => { await page.evaluate(([cc, ff]) => { nmb.loudAt = 0; nameMarkBuddyCue(cc, ff); }, [c, from]); await page.waitForTimeout(wait); return expr(); };
  const cheer = await cue('cheer', '', 1700);
  if (cheer !== 'excited') fails.push(`cheer: ${cheer}`);
  await settled();
  const err = await cue('startle', 'error', 1700);
  if (err !== 'surprised') fails.push(`error: ${err}`);
  await settled();
  const think = await cue('think', '', 200);
  const rest = await cue('rest', '', 200);
  if (think !== 'serious' || (rest !== base && rest !== 'calm')) fails.push(`think: ${think} then ${rest}`);
  // Away: drowsy after three minutes holds a sleepy face; input lifts it,
  // with a wave.
  await page.waitForFunction(() => !nmb.exprTimer, null, { timeout: 8000 });
  // On Lively: Calm, the default, rests from four seconds after the last input and goes straight to its nap, with no
  // drowsy stage between (`nameMarkBuddyAtRest`, L-general-3388).
  const activity = await page.evaluate(() => { const was = prefs.get('avatar-buddy-actions', null); prefs.set('avatar-buddy-actions', 'normal'); return was; });
  const away = await page.evaluate(async () => {
    nmb.loudAt = 0; // the calm budget: the earlier cues spent it
    nmb.awakeUntil = 0; // a click or hover holds it awake, and then no drowsy face is held
    nmb.lastInput = Date.now() - 4 * 60 * 1000;
    // Four idle minutes ago also means its last poke and reaction are old (a reacting buddy's tick does nothing, and a wave waits out the last loud act).
    nmb.lastPoke = 0; nmb.reactAt = 0; nmb.loudAt = 0;
    nmb.lastAct = '';
    // Private to avatars.js (one closure): arm it, and boot's timerFns kept the callback.
    nameMarkBuddySchedule(); clearTimeout(nmb.timer); nmb.timer = 0;
    window.__timerFns.nameMarkBuddyTick(true);
    // The held face, not the shown one: the tick may also pick an act whose own face shows for two seconds over the hold (a facepalm's unimpressed, CI on e81ca140).
    const sleepy = nmb.exprHold || '';
    // Cleared to rest: a peek the tick chose ends in `emerge` (out from behind the panel first, avatars-act.js), and
    // an act in flight is never interrupted by a wave, so that is cleared too (CI on #222: act emerge, no wave).
    for (let i = 0; nmb.act && i < 3; i++) nameMarkBuddyAct('');
    // The tick itself may have done something loud (and so set the gap a wave waits out).
    nmb.loudAt = 0;
    nmb.lastInput = Date.now() - 4 * 60 * 1000;
    nmb.loudAt = 0;
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'a' }));
    return { cls: document.getElementById('nm-buddy').className, sleepy, act: nmb.act, after: document.getElementById('nm-buddy').dataset.expr || '' };
  });
  await page.evaluate((was) => (was === null ? prefs.remove('avatar-buddy-actions') : prefs.set('avatar-buddy-actions', was)), activity);
  if (away.sleepy !== 'sleepy' || away.act !== 'wave' || away.after !== 'happy') fails.push(`away: ${JSON.stringify(away)}`);
  await page.waitForTimeout(2500);
  // A drift at rest, and back. A reacting buddy's tick does nothing by design (a toast, the hour's chime or a window
  // change lands a reaction of its own, and a slow runner delivers one late), so it is waited out by its state, not a sleep.
  //: The state reader is on the companion's kit (window.AvatarKit), not a global.
  await page.waitForFunction(() => window.AvatarKit.nameMarkBuddyState() !== 'reacting', null, { timeout: 8000 });
  const drift = await page.evaluate(async () => {
    nmb.exprHold = '';
    clearTimeout(nmb.exprTimer);
    nmb.exprTimer = 0;
    nameMarkBuddyExpress('');
    // nameMarkBuddyDrift is private to avatars.js (one closure): a tick calls it on a roll under 0.35 (and the
    // remark's roll, under 0.05, comes first), so the roll is held at 0.1 for the one tick.
    const roll = Math.random;
    Math.random = () => 0.1;
    const b = document.getElementById('nm-buddy');
    //: What the tick saw, for a run where it did not drift (it returns early on each of these).
    const saw = { state: b.dataset.state || '', anim: nmb.anim?.playState || '', glide: nmb.glideAnim?.playState || '', react: Date.now() - Math.max(nmb.reactAt || 0, nmb.lastPoke || 0), hour: new Date().getHours(), seed: b.dataset.seed || '', cls: b.className, act: nmb.act || '', away: !!nmb.away, cover: nameMarkBuddyBehindCover(), menu: nameMarkBuddyMenuOpen(), still: nameMarkBuddyStill(), hidden: document.hidden, pose: b.dataset.pose || '', idle: Date.now() - nmb.lastInput, hold: nmb.exprHold || '' };
    try { window.__timerFns.nameMarkBuddyTick(true); } finally { Math.random = roll; }
    return { expr: b.dataset.expr || '', saw, after: { cls: b.className, act: nmb.act || '', hold: nmb.exprHold || '', timer: !!nmb.exprTimer } };
  });
  if (!drift.expr) fails.push(`drift: no change ${JSON.stringify(drift)}`);
  // Cost of a swap, uncached and cached.
  // Its event faces were drawn ahead in idle time: a swap to any of them is
  // a cached picture. A face never drawn (dramatic) is reported, not judged.
  const cost = await page.evaluate(() => {
    const t = (e) => { const a = performance.now(); nameMarkBuddyExpress(e, 0); return performance.now() - a; };
    // The list is private to avatars.js (its NMB_EXPR_EVENTS), so it is repeated here.
    const events = ['happy', 'laughing', 'excited', 'surprised', 'serious', 'sleepy', 'unimpressed', 'love', 'dizzy'].map(t);
    t('');
    const fresh = t('dramatic');
    t('');
    return { events: +Math.max(...events).toFixed(2), fresh: +fresh.toFixed(1) };
  });
  if (cost.events > 4) fails.push(`cost: ${JSON.stringify(cost)}`);
  console.log(JSON.stringify({ hello, back, cheer, err, think, rest, away, drift, cost }));
  // Its size: Large from its menu (the figure 1.3 times, its contact line
  // where it was), then the corner handle dragged outward (kept, and shown
  // in Appearance as its own size), then Medium again.
  const size = {};
  await page.evaluate(() => {
    const buddy = document.getElementById('nm-buddy');
    // Where it would land when dropped there: left floating over a page, its own look for controls under it walks it off.
    nameMarkBuddyIndexReset();
    nameMarkBuddyMoveTo(buddy, nameMarkBuddyDrop(700, 400), true);
    clearTimeout(nmb.timer);
  });
  await page.waitForTimeout(1500);
  const rect = () => page.evaluate(() => { const r = document.querySelector('#nm-buddy .nm-buddy-face').getBoundingClientRect(); // Its contact line (feet, or seat when it sits): a fraction of the drawn box, so it is the same line at any size.
    const pose = document.getElementById('nm-buddy').dataset.pose;
    const line = (pose === 'hang' ? NMB_GRIP : pose === 'float' ? NMB_H / 2 : pose === 'sit' ? NMB_SEAT : NMB_FEET - 1) / NMB_H;
    return { h: +r.height.toFixed(1), contact: +(r.top + r.height * line).toFixed(1), bottom: +r.bottom.toFixed(1), top: +r.top.toFixed(1), right: +r.right.toFixed(1), left: +r.left.toFixed(1) }; });
  // A size change is eased: read once the figure has stopped changing (3 reads 80ms apart alike), not at a fixed time.
  const settledRect = async () => {
    let last = JSON.stringify(await rect()); let same = 0;
    for (let i = 0; i < 40 && same < 3; i += 1) { await page.waitForTimeout(80); const now = JSON.stringify(await rect()); same = now === last ? same + 1 : 0; last = now; }
    return JSON.parse(last);
  };
  size.medium = await rect();
  // The figure scales about the line it touches its perch (the face's transform-origin: its soles standing, its seat sitting, its hands hanging, by pose), not its box's bottom, so that line is what must stay put.
  size.edge = await page.evaluate(() => Number.parseFloat(getComputedStyle(document.querySelector('#nm-buddy .nm-buddy-face')).transformOrigin.split(' ')[1]));
  // The handle: hidden at rest (the pointer away), shown on hover and on
  // the keyboard's focus.
  const gripState = () => page.evaluate(() => { const cs = getComputedStyle(document.querySelector('#nm-buddy .nmb-size-grip')); return `${cs.visibility}/${cs.opacity}`; });
  await page.mouse.move(5, 5);
  await page.waitForTimeout(300);
  size.gripAtRest = await gripState();
  await page.evaluate(() => document.querySelector('#nm-buddy .nm-buddy-face').focus({ focusVisible: true }));
  await page.keyboard.press('Shift');
  await page.waitForTimeout(250);
  size.gripOnFocus = await gripState();
  await page.evaluate(() => document.activeElement?.blur());
  if (size.gripAtRest !== 'hidden/0') fails.push(`grip at rest: ${size.gripAtRest}`);
  const fc = [size.medium.left + 32, size.medium.top + 40];
  await page.mouse.click(fc[0], fc[1], { button: 'right' });
  await page.waitForTimeout(250);
  await page.evaluate(() => { [...nmb.menu.querySelectorAll('button')].find((b) => /Large/.test(b.textContent)).click(); });
  await page.waitForTimeout(250);
  size.large = await settledRect();
  size.largeSaved = await page.evaluate(() => localStorage.getItem('avatar-buddy-size'));
  if (Math.abs(size.large.h / size.medium.h - 1.3) > 0.02 || Math.abs(size.large.contact - size.medium.contact) > 3.5) fails.push(`size large: ${JSON.stringify(size)}`);
  // The handle, dragged out from its corner: straight away from the line it stands, sits or hangs on (which side that is depends on the pose it happens to be in).
  await page.mouse.move(size.large.left + 30, size.large.top + 40);
  await page.waitForTimeout(200);
  const grip = await page.evaluate(() => { const g = document.querySelector('#nm-buddy .nmb-size-grip').getBoundingClientRect(); const f = document.querySelector('#nm-buddy .nm-buddy-face'); const fr = f.getBoundingClientRect(); const oy = fr.top + Number.parseFloat(getComputedStyle(f).transformOrigin.split(' ')[1]) * (nmb.scale || 1); const gx = g.left + g.width / 2; const gy = g.top + g.height / 2; const len = Math.hypot(gx - (fr.left + fr.width / 2), gy - oy) || 1; return { x: gx, y: gy, ux: (gx - (fr.left + fr.width / 2)) / len, uy: (gy - oy) / len, shown: getComputedStyle(document.querySelector('#nm-buddy .nmb-size-grip')).opacity }; });
  if (process.env.SCRATCH) await page.screenshot({ path: `${process.env.SCRATCH}/companion-size-grip.png`, clip: { x: size.large.left - 40, y: size.large.top - 30, width: 180, height: 180 } });
  await page.mouse.move(grip.x, grip.y);
  await page.mouse.down();
  for (let i = 1; i <= 6; i += 1) { await page.mouse.move(grip.x + grip.ux * i * 7, grip.y + grip.uy * i * 7); await page.waitForTimeout(16); }
  await page.mouse.up();
  await page.waitForTimeout(200);
  size.dragged = await settledRect();
  size.draggedSaved = await page.evaluate(() => localStorage.getItem('avatar-buddy-size'));
  size.gripShown = grip.shown;
  if (grip.shown !== '1') fails.push(`grip on hover: ${grip.shown}`);
  await page.evaluate(() => openSettingsModal('appearance'));
  await page.waitForTimeout(500);
  size.select = await page.evaluate(() => { const s = $('avatar-buddy-size'); return s.options[s.selectedIndex]?.textContent || ''; });
  await page.evaluate(async () => { await ensureModule('settingsControls'); const s = $('avatar-buddy-size'); s.value = '1'; s.dispatchEvent(new Event('change', { bubbles: true })); });
  await page.keyboard.press('Escape');
  await page.waitForTimeout(250);
  size.back = await settledRect();
  if (!(Number(size.draggedSaved) > 1.3) || !/As you sized it/.test(size.select) || Math.abs(size.back.h - size.medium.h) > 1) fails.push(`size drag: ${JSON.stringify(size)}`);
  console.log('size', JSON.stringify(size));
  if (process.env.SCRATCH) {
    // A strip of its faces, as drawn on the companion.
    const seed = await page.evaluate(() => document.getElementById('nm-buddy').dataset.seed);
    await page.evaluate((sd) => {
      const sheet = document.createElement('div');
      sheet.id = 'expr-sheet';
      Object.assign(sheet.style, { position: 'fixed', left: '0', top: '0', zIndex: '99999', background: '#f7f6f3', display: 'flex', gap: '10px', padding: '14px', font: '12px sans-serif', color: '#222' });
      for (const e of ['', 'happy', 'laughing', 'excited', 'surprised', 'serious', 'sleepy', 'unimpressed', 'calm', 'love']) {
        const cell = document.createElement('div');
        Object.assign(cell.style, { display: 'grid', justifyItems: 'center', gap: '4px' });
        const fig = nameCharacterFigure(sd, e);
        Object.assign(fig.style, { position: 'relative', width: '64px', height: '92px', display: 'block' });
        const l = document.createElement('div');
        l.textContent = e || 'its own';
        cell.append(fig, l);
        sheet.appendChild(cell);
      }
      document.body.appendChild(sheet);
    }, seed);
    await page.waitForTimeout(400);
    await page.screenshot({ path: `${process.env.SCRATCH}/companion-expressions.png`, clip: { x: 0, y: 0, width: 760, height: 130 } });
  }
  await browser.close();
  for (const f of fails) console.log(f);
  console.log(fails.length ? 'FAIL' : 'PASS');
  process.exitCode = fails.length ? 1 : 0;
})();
