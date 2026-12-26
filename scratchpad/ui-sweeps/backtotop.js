// Back-to-top on every tab: wheel the tab's real scroller down, press #scroll-top, measure
// the scroller's scrollTop before and after, and elementFromPoint at the button's centre.
//   BASE=http://127.0.0.1:8781 W=1440 H=900 node scratchpad/ui-sweeps/backtotop.js
const { boot } = require('./lib.js');
const W = +(process.env.W || 1440), H = +(process.env.H || 900);
(async () => {
  const phone = W < 600;
  const { browser, page } = await boot({ viewport: { width: W, height: H }, ...(phone ? { hasTouch: true, isMobile: true } : {}) });
  // A page that cannot scroll offers no button (L-general-715), even straight after a long one was
  // left. Run before the seeding, so on a fresh data directory every tab here is short.
  const tabs = ['dashboard', 'chat', 'notes', 'library', 'graph', 'timeline', 'reminders', 'documents'];
  const stray = [];
  for (const tab of tabs) {
    await page.evaluate((t) => switchTab(t), tab);
    await page.waitForTimeout(1200);
    const short = await page.evaluate(() => { const t = scrollTopTargetEl(); return { still: !t || t.scrollHeight <= t.clientHeight + 4, shown: document.getElementById('scroll-top').classList.contains('visible') }; });
    console.log('short ' + tab + ' cannotScroll=' + short.still + ' shown=' + short.shown);
    if (short.still && short.shown) stray.push('short:' + tab);
  }
  await page.evaluate(async () => {
    if ((await (await fetch('/api/entries?limit=1')).json()).length === 0 || true) {
      const words = 'alpha beta gamma delta epsilon zeta eta theta iota kappa lambda mu'.split(' ');
      for (let i = 0; i < 80; i++) await apiJson('/entries', { method: 'POST', body: JSON.stringify({ content: `# Note ${i}\n\n` + words.join(' ') + `\n- [ ] todo ${i}`, defer_filing: true }) });
    }
  });
  const rows = [];
  for (const tab of tabs) {
    await page.evaluate((t) => switchTab(t), tab);
    await page.waitForTimeout(1500);
    const info = await page.evaluate(() => {
      const t = scrollTopTargetEl();
      window.__t = t;
      return { target: t ? (t.id || t.className) : null, sh: t && t.scrollHeight, ch: t && t.clientHeight };
    });
    await page.mouse.move(W / 2, H / 2);
    for (let i = 0; i < 40; i++) { await page.mouse.wheel(0, 300); await page.waitForTimeout(25); }
    // Touch contexts ignore the wheel: scroll the real scroller directly.
    await page.evaluate(() => { const t = window.__t; if (t && t.scrollHeight > t.clientHeight + 800 && t.scrollTop < 500) t.scrollTop = 3000; });
    await page.evaluate(() => { if (window.__t?.closest('#tab-documents')) window.__t.scrollTop -= 40; });
    await page.waitForTimeout(700);
    const before = await page.evaluate(() => ({ top: window.__t && window.__t.scrollTop, vis: document.getElementById('scroll-top').classList.contains('visible') }));
    let hit = null, after = null;
    if (before.vis) {
      hit = await page.evaluate(() => { const b = document.getElementById('scroll-top'); const r = b.getBoundingClientRect(); const e = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); return e === b || b.contains(e) ? 'button' : (e && (e.id || e.className)); });
      await page.click('#scroll-top', { timeout: 3000 }).catch((e) => { hit = 'clickfail ' + String(e).slice(0, 60); });
      await page.waitForTimeout(3000);
      after = await page.evaluate(() => window.__t.scrollTop);
    }
    rows.push({ tab, ...info, before: before.top, visible: before.vis, hit, after });
  }
  // The documents editor: scrolls past one screen, the button shows, the press scrolls the
  // editor's own scroller to 0 and leaves the caret and focus where they were.
  const { openDoc } = require('./docopen.js');
  const content = Array.from({ length: 200 }, (_, i) => `## Heading ${i}\n\nParagraph ${i} lorem ipsum dolor sit amet.\n`).join('\n');
  await openDoc(page, { title: 'Back to top probe', content });
  await page.waitForTimeout(800);
  // On a phone the document opens in its preview: follow whichever pane is on screen.
  const editorUp = await page.evaluate(() => document.querySelector('#doc-editor').getClientRects().length > 0);
  const sc = editorUp ? '#doc-editor .cm-scroller' : '#doc-preview';
  if (editorUp) await page.click('#doc-editor .cm-content .cm-line >> nth=3');
  const sel0 = await page.evaluate(() => { const s = getSelection(); return s.anchorOffset + ':' + (s.anchorNode && s.anchorNode.textContent.slice(0, 12)); });
  const hidden0 = await page.evaluate(() => document.getElementById('scroll-top').classList.contains('visible'));
  await page.evaluate((q) => { document.querySelector(q).scrollTop = 200; }, sc);
  await page.waitForTimeout(500);
  const small = await page.evaluate(() => document.getElementById('scroll-top').classList.contains('visible'));
  await page.evaluate((q) => { const e = document.querySelector(q); e.scrollTop = e.clientHeight * 3; }, sc);
  await page.waitForTimeout(700);
  //: A narrow document holds the arrow while you read on and shows it as you head back (`docReadingOn`).
  await page.evaluate((q) => { document.querySelector(q).scrollTop -= 40; }, sc);
  await page.waitForTimeout(500);
  const dBefore = await page.evaluate((q) => ({ top: document.querySelector(q).scrollTop, vis: document.getElementById('scroll-top').classList.contains('visible') }), sc);
  let dHit = null, dAfter = null, kept = null;
  if (dBefore.vis) {
    dHit = await page.evaluate(() => { const b = document.getElementById('scroll-top'); const r = b.getBoundingClientRect(); const e = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); return e === b || b.contains(e) ? 'button' : (e && (e.id || e.className)); });
    await page.click('#scroll-top');
    await page.waitForTimeout(3000);
    dAfter = await page.evaluate((q) => document.querySelector(q).scrollTop, sc);
    kept = await page.evaluate((s0) => { const s = getSelection(); return { sameSel: s0 === s.anchorOffset + ':' + (s.anchorNode && s.anchorNode.textContent.slice(0, 12)), inEditor: !!document.activeElement.closest('#doc-editor') }; }, sel0);
  }
  rows.push({ tab: 'documents', target: 'cm-scroller', sh: 0, ch: 0, before: dBefore.top, visible: dBefore.vis, hit: dHit, after: dAfter });
  console.log('documents: shownAfter200px=' + small + ' shownBeforeAnyScroll=' + hidden0 + ' kept=' + JSON.stringify(kept));
  const docBad = small || hidden0 || !dBefore.vis || dHit !== 'button' || dAfter > 5 || !kept || !kept.sameSel || (editorUp && !kept.inEditor);
  console.table(rows);
  const bad = rows.filter((r) => r.sh > r.ch + 800 && (!r.visible || r.hit !== 'button' || r.after > 5));
  if (docBad) bad.push({ tab: 'documents' });
  for (const tab of stray) bad.push({ tab });
  console.log(bad.length ? 'FAIL ' + JSON.stringify(bad.map((r) => r.tab)) : 'PASS');
  await browser.close();
  process.exit(bad.length ? 1 : 0);
})();
