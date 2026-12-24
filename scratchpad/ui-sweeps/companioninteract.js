// Round 5, interactions: petted (the pointer resting on it), tossed (let go
// while moving fast: it flies on and lands on a perch near where it would
// come down; a slow let-go is an ordinary drop), and its eyes on a near
// pointer (tracking as it moves, and not at all with Faces follow the
// pointer off). Env: KIND (me), SCRATCH (a shot mid-toss). Exits 1 on any
// of them not happening, or happening when it should not.
const { boot } = require('./lib.js');
(async () => {
  const { browser, page } = await boot({ viewport: { width: 1440, height: 900 } });
  const fails = [];
  await page.evaluate(async (k) => { await ensureModule('settingsControls'); const b = $('avatar-buddy'); b.value = k; b.dispatchEvent(new Event('change', { bubbles: true })); }, process.env.KIND || 'me');
  // Owner decision 55: the default rest is "mains" (it walks and acts on its own); this sweep reads a figure that stays where it was put, so it says "still".
  await page.evaluate(() => { prefs.set('avatar-buddy-rest', 'still'); syncNameMarkBuddy(); });
  await page.evaluate(() => { localStorage.removeItem('nm-buddy-spots'); document.documentElement.dataset.avatarFollow = 'on'; });
  await page.evaluate(() => revealTab('notes'));
  await page.waitForTimeout(3000);
  // Placed where it would land when dropped there: left floating over a page it is walked off by its own look for
  // controls under it, and the pointer is then no longer on it.
  const put = (x, y) => page.evaluate(([px, py]) => { const b = document.getElementById('nm-buddy'); nameMarkBuddyIndexReset(); nameMarkBuddyMoveTo(b, nameMarkBuddyDrop(px, py), true); clearTimeout(nmb.timer); nmb.placeTimer = 1; nameMarkBuddyAct(''); clearTimeout(nmb.timer); }, [x, y]);
  const faceMid = () => page.evaluate(() => { const r = document.querySelector('#nm-buddy .nm-buddy-face').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; });
  // Petted.
  await put(700, 420);
  await page.mouse.move(100, 100);
  let f = await faceMid();
  await page.mouse.move(f[0], f[1], { steps: 4 });
  // Until the pat has landed (its wiggle is short, so a fixed wait can miss it on a loaded machine; on CI
  // slice 3, 2026-12-07, it landed after 3 s, during the second pass below, which then read as a second pet).
  await page.waitForFunction(() => nmb.act === 'wiggle', null, { timeout: 8000 }).catch(() => {});
  // A face drawn from a name wears `data-expr` happy; Atlas has no `data-expr` (its face is its mood, and
  // a pet's happy is its mood, L-ui-modernisation-101), so its pet reads as the wiggle on the figure.
  const pet = await page.evaluate(() => { const b = document.getElementById('nm-buddy'); return { act: nmb.act, wiggle: b.classList.contains('nmb-act-wiggle'), atlas: !!b.querySelector('.nm-atlas'), expr: b.dataset.expr || '' }; });
  if (pet.act !== 'wiggle' || !pet.wiggle || (!pet.atlas && pet.expr !== 'happy')) fails.push(`petted: ${JSON.stringify(pet)}`);
  await page.mouse.move(100, 100);
  await page.waitForTimeout(1200);
  await page.mouse.move(f[0], f[1], { steps: 3 });
  await page.waitForTimeout(1400);
  const again = await page.evaluate(() => nmb.act);
  if (again === 'wiggle') fails.push('petted twice inside 15s');
  await page.mouse.move(100, 100);
  // Eyes: near and moving, they track; with the setting off, they do not.
  await put(700, 420);
  await page.evaluate(() => { nameMarkBuddyRelease(); nmb.target = null; nmb.lastMove = null; });
  f = await faceMid();
  const eyes = [];
  for (const dx of [-120, -60, 60, 120]) {
    await page.mouse.move(f[0] + dx, f[1] - 40, { steps: 2 });
    //: Sampled once the gaze has settled (two equal non-zero reads), not on a timer: one run read 0 at 160ms (L-general-1773).
    // The look is written on the elements that read it, each property only on its own readers (`nameMarkBuddyAim.reads`, L-ui-modernisation-367), not on #nm-buddy.
    const readEye = () => page.evaluate(() => { const r = document.querySelector('#nm-buddy').querySelector(nameMarkBuddyAim.reads['--nmb-ex']); return Number(r && r.style.getPropertyValue('--nmb-ex')) || 0; });
    let last = await readEye();
    for (let t = 0; t < 30; t += 1) { await page.waitForTimeout(100); const now = await readEye(); if (now !== 0 && now === last) break; last = now; }
    eyes.push(last);
  }
  const tracked = eyes[0] < 0 && eyes[3] > 0;
  if (!tracked) fails.push(`eyes near: ${eyes}`);
  await page.mouse.move(100, 100);
  await page.waitForTimeout(3000);
  await page.evaluate(() => { document.documentElement.dataset.avatarFollow = 'off'; nameMarkBuddyRelease(); nmb.target = null; nmb.lastMove = null; });
  // Atlas's own glances (atlas-micro.js, the only caller of the global `nameMarkBuddyAim`) still look round with the
  // setting off, never at the pointer (L-ui-modernisation-98): eyes on at the check count against it unless a micro look away from the pointer ran.
  await page.evaluate(() => { const aim = window.nameMarkBuddyAim; window.__microLooks = []; window.nameMarkBuddyAim = Object.assign(function (point, ...rest) { window.__microLooks.push(!!point && !!nmb.pointer && point[0] === nmb.pointer[0] && point[1] === nmb.pointer[1]); return aim.call(this, point, ...rest); }, aim); });
  const off = [];
  // Passing above the face, never over it: the pointer on the face is a touch (nameMarkBuddyHover's
  // brighten), which looks with the setting off too; at f[1] - 40 the pass from -120 to +120 crossed it.
  const passY = await page.evaluate(() => document.querySelector('#nm-buddy .nm-buddy-face').getBoundingClientRect().top - 24);
  // Slowly (a pointer passing, not a sudden flick, which still catches it).
  for (const dx of [-120, 120]) {
    // Slowly: a pointer passing at under 400px a second, paced by the clock (24 steps in one burst on a fast
    // machine is a flick of thousands of px a second, which still catches its eye).
    const from = await page.evaluate(() => [window.__mx ?? 100, window.__my ?? 100]);
    for (let i = 1; i <= 24; i += 1) { await page.mouse.move(from[0] + ((f[0] + dx) - from[0]) * i / 24, from[1] + (passY - from[1]) * i / 24); await page.waitForTimeout(30); }
    await page.evaluate(([mx, my]) => { window.__mx = mx; window.__my = my; }, [f[0] + dx, passY]);
    await page.waitForTimeout(200);
    // Its eyes move only while it attends (the CSS keys the look on nmb-attend).
    off.push(await page.evaluate(() => { const looks = window.__microLooks.splice(0); return { attend: document.getElementById('nm-buddy').classList.contains('nmb-attend'), micro: looks.length, atPointer: looks.some(Boolean) }; }));
  }
  if (off.some((o) => o.attend && (o.atPointer || !o.micro))) fails.push(`eyes with the setting off: ${JSON.stringify(off)}`);
  await page.evaluate(() => { document.documentElement.dataset.avatarFollow = 'on'; });
  await page.mouse.move(100, 100);
  // Tossed: a fast pull to the right and let go at speed.
  // Each throw draws its own bounce, grip and air (Math.random): the same pull came down on the far side of the window
  // in one run and on the sidebar's edge in the next (a hard landing carries it over the other way, by roll). The sweep's seed (companion-throw.js) makes the flight one flight: seed 1 comes down on the status bar, to the right.
  await page.evaluate(async (seed) => { await ensureModule('companionThrow'); nameMarkBuddyThrow.sweep.companionThrowSeed.seed = seed; }, Number(process.env.SEED || 1));
  await put(300, 420);
  f = await faceMid();
  await page.mouse.move(f[0], f[1]);
  await page.mouse.down();
  // The let-go speed is read from the input's own time (event.timeStamp), so the pull is sent with its own clock: 12ms a
  // step however loaded the machine is (a round trip of 12ms is 40 to 100 on a four-core box running other sweeps, which
  // read the same pull as a slow one, or as stopped before the release, and came down as a drop).
  const cdp = await page.context().newCDPSession(page);
  const t0 = Date.now() / 1000;
  const send = (type, x, y, i) => cdp.send('Input.dispatchMouseEvent', { type, x, y, button: 'left', buttons: type === 'mouseReleased' ? 0 : 1, clickCount: type === 'mouseMoved' ? 0 : 1, timestamp: t0 + i * 0.012 });
  for (let i = 1; i <= 6; i += 1) await send('mouseMoved', f[0] + i * 30, f[1] - i * 6, i);
  await send('mouseReleased', f[0] + 180, f[1] - 36, 7);
  await page.mouse.move(f[0] + 180, f[1] - 36);
  await page.waitForTimeout(150);
  const flying = await page.evaluate(() => ({ thrown: nmb.thrown && nmb.thrown.v ? nmb.thrown : null, running: !!nmb.flight }));
  if (process.env.SCRATCH) await page.screenshot({ path: `${process.env.SCRATCH}/toss-midflight.png`, clip: { x: 250, y: 200, width: 900, height: 450 } });
  // Until it has come down (the flight ends and its landing is recorded), not a fixed time on a loaded machine.
  await page.waitForFunction(() => !nmb.flight && nmb.thrown && nmb.thrown.to, null, { timeout: 8000 }).catch(() => {});
  await page.waitForTimeout(300);
  const landed = await page.evaluate(() => ({ at: [Math.round(nmb.x), Math.round(nmb.y)], perch: nmb.perch, pose: nmb.pose, spots: localStorage.getItem('nm-buddy-spots'), to: (nmb.thrown && nmb.thrown.to) || null }));
  const toss = { flying, landed };
  // The throw is now a gravity flight (companion-throw.js): `nmb.thrown` holds its release speed, and it comes down
  // where its plan lands it (`nmb.thrown.to`, set at the landing): it must be where it was told to land.
  const far = landed.to ? Math.hypot(landed.at[0] - landed.to[0], landed.at[1] - landed.to[1]) : Infinity;
  if (!flying.thrown || !flying.running || landed.at[0] <= 300 || far > 200 || !landed.spots || landed.spots === '{}') fails.push(`toss: ${JSON.stringify(toss)} far ${Math.round(far)}`);
  // A slow let-go is a drop, not a toss.
  await page.evaluate(() => { nmb.thrown = null; });
  await put(700, 420);
  f = await faceMid();
  await page.mouse.move(f[0], f[1]);
  await page.mouse.down();
  for (let i = 1; i <= 6; i += 1) { await page.mouse.move(f[0] + i * 10, f[1]); await page.waitForTimeout(40); }
  await page.waitForTimeout(250);
  await page.mouse.up();
  await page.waitForTimeout(900);
  const slow = await page.evaluate(() => nmb.thrown && nmb.thrown.v ? nmb.thrown.v : null);
  if (slow) fails.push('a slow let-go was tossed');
  // Still: no petting. `data-motion="reduced"` alone no longer stills it (avatars.js nameMarkBuddyMotion: its own setting decides), so use Avatar animation off.
  await page.mouse.move(100, 100);
  await page.evaluate(() => { document.documentElement.dataset.avatarMotion = 'off'; nmb.pettedAt = 0; nameMarkBuddyAct(''); nmb.sweep.nameMarkBuddyPet(); });
  const stillPet = await page.evaluate(() => nmb.act);
  await page.evaluate(() => { delete document.documentElement.dataset.avatarMotion; });
  if (stillPet === 'wiggle') fails.push('petted while still');
  console.log(JSON.stringify({ pet, again, eyes, off, toss: { ...toss, far: Math.round(far) }, slow }));
  await browser.close();
  for (const x of fails) console.log(x);
  console.log(fails.length ? 'FAIL' : 'PASS');
  process.exitCode = fails.length ? 1 : 0;
})();
