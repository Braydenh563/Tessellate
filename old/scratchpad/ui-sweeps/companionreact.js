// Round 5: what the companion notices in the app, each from the real event:
// a long note opened (Show more) reads along, a private one covers its
// eyes, the graph laid out again gets a peek, a longer capture streak one
// cheer (and not the same count twice), a night tick a yawn, a toast a look.
// Also: no two within 6s, none under Reduce motion. Env: KIND (me),
// SCRATCH (shots). Exits 1 when a reaction does not come from its event, a
// rate limit or Reduce motion is not respected.
const { boot } = require('./lib.js');
(async () => {
  const { browser, page } = await boot({ timerFns: true, daytime: true, viewport: { width: 1440, height: 900 } });
  const fails = [];
  await page.evaluate(async (k) => { await ensureModule('settingsControls'); const b = $('avatar-buddy'); b.value = k; b.dispatchEvent(new Event('change', { bubbles: true })); }, process.env.KIND || 'me');
  // Two long notes to open.
  const ids = await page.evaluate(async () => {
    const body = (n) => `Long note ${n} for the companion. ${'A sentence that goes on for a while, with enough words to need a Show more. '.repeat(24)}`;
    const a = await apiJson('/entries', { method: 'POST', body: JSON.stringify({ content: body('one') }) });
    const b = await apiJson('/entries', { method: 'POST', body: JSON.stringify({ content: body('two') }) });
    return [a.id || a.entry?.id, b.id || b.entry?.id];
  });
  await page.evaluate(() => revealTab('notes'));
  await page.evaluate(() => typeof loadEntries === 'function' && loadEntries()).catch(() => {});
  await page.waitForTimeout(3000);
  const reset = () => page.evaluate(() => { nmb.reactAt = 0; nmb.reactCool = {}; nmb.reactLog = []; nmb.reacted = ''; nameMarkBuddyAct(''); });
  const reacted = () => page.evaluate(() => nmb.reacted || '');
  const openNote = async (id) => {
    const found = await page.evaluate((i) => {
      const li = document.querySelector(`#tab-notes li[data-id="${i}"]`);
      const more = li?.querySelector('.entry-more');
      if (!more) return false;
      more.scrollIntoView({ block: 'center' });
      return true;
    }, id);
    if (!found) return false;
    await page.click(`#tab-notes li[data-id="${id}"] .entry-more`);
    await page.waitForTimeout(250);
    return true;
  };
  // A long note: reads along.
  await reset();
  if (!(await openNote(ids[0]))) fails.push('no Show more on the long note');
  const read = { kind: await reacted(), glasses: await page.evaluate(() => document.getElementById('nm-buddy').classList.contains('nmb-reading')) };
  if (read.kind !== 'read' || !read.glasses) fails.push(`long note: ${JSON.stringify(read)}`);
  if (process.env.SCRATCH) {
    const b = await page.evaluate(() => { const r = document.querySelector('#nm-buddy .nm-buddy-face').getBoundingClientRect(); return [r.left, r.top]; });
    await page.screenshot({ path: `${process.env.SCRATCH}/react-read.png`, clip: { x: Math.max(0, b[0] - 40), y: Math.max(0, b[1] - 30), width: 150, height: 150 } });
  }
  // Too soon for another: the gap holds.
  await page.evaluate(() => { nmb.reacted = ''; });
  await page.evaluate(() => toast('Too soon'));
  await page.waitForTimeout(300);
  if (await reacted()) fails.push('a second reaction inside 6s');
  // A private note: covers its eyes.
  await reset();
  await page.evaluate((i) => { const e = allEntries.find((x) => String(x.id) === String(i)); if (e) e.is_private = true; }, ids[1]);
  // Standing in the open, so its arms are free to cover its eyes: on a real perch (`nameMarkBuddyDrop`), never on the air.
  // A figure staged on the air is "perch gone" to the look (INBOX 582), which takes it down and ends the act; under 4x to 6x CPU
  // that look landed inside the read below (L-world-class-927: 9 of 12 private notes with the act gone on air, 0 of 9 on a perch).
  await page.evaluate(() => { const b = document.getElementById('nm-buddy'); b.classList.remove('nmb-reading'); const spot = AvatarKit.nameMarkBuddyDrop(1100, 300, 400); if (spot) nameMarkBuddyMoveTo(b, spot, true); nmb.placeTimer = 1; });
  if (!(await openNote(ids[1]))) fails.push('no Show more on the second note');
  const priv = { kind: await reacted(), act: await page.evaluate(() => nmb.act) };
  if (priv.kind !== 'private' || priv.act !== 'hide') fails.push(`private note: ${JSON.stringify(priv)}`);
  if (process.env.SCRATCH) {
    await page.waitForTimeout(700);
    const b = await page.evaluate(() => { const r = document.querySelector('#nm-buddy .nm-buddy-face').getBoundingClientRect(); return [r.left, r.top]; });
    await page.screenshot({ path: `${process.env.SCRATCH}/react-hide.png`, clip: { x: Math.max(0, b[0] - 40), y: Math.max(0, b[1] - 30), width: 150, height: 150 } });
  }
  // A toast: a look.
  await reset();
  await page.evaluate(() => toast('Something new'));
  await page.waitForTimeout(400);
  const toastKind = await reacted();
  if (toastKind !== 'toast') fails.push(`toast: ${toastKind}`);
  // Every other way to a note goes through flashEntry (search, a link, the
  // palette, the Library, the timeline): the palette's jump reads along.
  await reset();
  // palette.js loads on its first gesture (L-general-153): open it, as a person would, before its jump.
  await page.evaluate(() => toggleAgentPalette());
  await page.waitForFunction(() => typeof cmdPaletteGoToNote === 'function', null, { timeout: 15000 });
  await page.evaluate((i) => { expandedNotes.delete(i); expandedNotes.delete(Number(i)); cmdPaletteGoToNote(Number(i)); }, ids[0]);
  await page.waitForTimeout(600);
  const jumped = await reacted();
  if (jumped !== 'read') fails.push(`palette jump to a long note: ${jumped}`);
  // The graph laid out again.
  await reset();
  // switchTab, not revealTab: the graph is a surface built on first open, and only switchTab builds it.
  await page.evaluate(() => switchTab('graph'));
  await page.waitForTimeout(2500);
  await reset();
  const changed = await page.evaluate(() => {
    const select = document.getElementById('graph-layout');
    const next = [...select.options].find((o) => o.value !== select.value);
    if (!next) return false;
    window.__layoutWas = select.value;
    select.value = next.value;
    select.dispatchEvent(new Event('change', { bubbles: true }));
    return next.value;
  });
  await page.waitForTimeout(800);
  const graph = await reacted();
  if (!changed || graph !== 'graph') fails.push(`graph (${changed}): ${graph}`);
  //: Put the layout back: it is saved to the server's ui_state, so the next sweep in a shared data dir drew the
  //: graph as a tree (deepflows' graph flow at 390 found its nodes in one column, under the controls).
  await page.evaluate(() => {
    const select = document.getElementById('graph-layout');
    if (!select || !window.__layoutWas) return;
    select.value = window.__layoutWas;
    select.dispatchEvent(new Event('change', { bubbles: true }));
  });
  await page.waitForTimeout(800);
  // The streak: a longer one cheers once; the same count does not.
  await reset();
  const streak = await page.evaluate(() => {
    localStorage.setItem('nm-buddy-streak', '3');
    nameMarkBuddyStreak(4);
    const first = nmb.reacted;
    nmb.reacted = ''; nmb.reactAt = 0;
    nameMarkBuddyStreak(4);
    return { first, again: nmb.reacted || '' };
  });
  if (streak.first !== 'streak' || streak.again) fails.push(`streak: ${JSON.stringify(streak)}`);
  // Night: a tick yawns.
  await reset();
  // It lives in a room (INBOX 1673): the graph test left its tab, so it is away until the page it lives on is shown again.
  await page.evaluate(() => revealTab('notes'));
  await page.waitForFunction(() => !nmb.away, null, { timeout: 15000 });
  // The tick decides nothing while it moves or reacts (nameMarkBuddyStateOf): wait until the streak's move has ended.
  await page.waitForFunction(() => !nmb.flight && ![nmb.anim, nmb.glideAnim].some((a) => a && a.playState === 'running') && !document.getElementById('nm-buddy').classList.contains('nmb-think'), null, { timeout: 15000 });
  const night = await page.evaluate(() => {
    nmb.lastPoke = 0; nmb.reactAt = 0;
    const orig = Date.prototype.getHours;
    Date.prototype.getHours = function () { return 23; };
    // The tick is private to avatars.js (one closure): armed once, boot's timerFns kept its callback.
    nameMarkBuddySchedule(); clearTimeout(nmb.timer); nmb.timer = 0;
    try { nmb.lastInput = Date.now(); window.__timerFns.nameMarkBuddyTick(true); } finally { Date.prototype.getHours = orig; }
    //: A tick that decides nothing says why: its state and its last move (CI job 145892251816: a step-aside walk, the
    //: top bar under a face behind the ride's clip line, `nameMarkBuddyFaceControls`).
    return { kind: nmb.reacted || '', act: nmb.act, state: document.getElementById('nm-buddy').dataset.state, moves: nmb.moves || 0, why: nmb.moveWhy || '' };
  });
  if (night.kind !== 'yawn' || night.act !== 'yawn') fails.push(`night: ${JSON.stringify(night)}`);
  // Reduce motion: nothing.
  await reset();
  const still = await page.evaluate(() => {
    MOTION.apply('off');
    const r = ['read', 'graph', 'streak', 'yawn', 'private', 'toast'].map((k) => nameMarkBuddyReact(k));
    MOTION.apply('follow');
    return r.some(Boolean);
  });
  if (still) fails.push('a reaction under Reduce motion');
  console.log(JSON.stringify({ read, priv, toastKind, jumped, graph, streak, night, still }));
  await page.evaluate((list) => Promise.all(list.map((i) => apiJson(`/entries/${i}`, { method: 'DELETE' }).catch(() => {}))), ids);
  await browser.close();
  for (const f of fails) console.log(f);
  console.log(fails.length ? 'FAIL' : 'PASS');
  process.exitCode = fails.length ? 1 : 0;
})();
