// UI Phase 11 item 2: the phone's + for a new note. The Notes dock's primary
// floats above the tab bar below 600, opens Capture with the box focused,
// waits while the "Add a note" bar is in sight, and hides while Capture is showing; at 1024 it is the dock's filled button.
const { boot } = require('./lib.js');
(async () => {
  const { page, browser } = await boot({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true });
  const errors = [];
  page.on('pageerror', (e) => errors.push(String(e).slice(0, 140)));
  await page.waitForTimeout(2500);
  // A list longer than the window, so the bar can scroll away: a fresh notebook gets the notes it lacks.
  await page.evaluate(async () => {
    for (let n = allEntries.length; n < 14; n += 1) await apiJson('/entries', { method: 'POST', body: JSON.stringify({ content: `Garden bed ${n}\n\nWhat grows here, and when it was sown.`, defer_filing: true }) });
    await refreshEntries();
    switchTab('notes'); showNotesSection('browse');
  });
  await page.waitForTimeout(1500);
  const findings = [];
  const fab = await page.evaluate(() => {
    const b = document.getElementById('notes-new-note');
    const r = b.getBoundingClientRect();
    const dock = document.getElementById('phone-tab-dock').getBoundingClientRect();
    return { floating: b.classList.contains('dock-fab') && b.parentElement.classList.contains('tab-page'), x: Math.round(r.left), right: Math.round(r.right), bottom: Math.round(r.bottom), h: Math.round(r.height), w: Math.round(r.width), dockTop: Math.round(dock.top), fixed: getComputedStyle(b).position };
  });
  console.log('fab', JSON.stringify(fab));
  if (!fab.floating) findings.push('the New note button is not floating at 390');
  if (fab.h < 44) findings.push('the + is under 44px: ' + fab.h);
  if (fab.bottom > fab.dockTop) findings.push(`the + (bottom ${fab.bottom}) overlaps the tab bar (top ${fab.dockTop})`);
  if (fab.right > 390) findings.push('the + hangs off the right edge');
  // One way to add in sight (Notes redesign): while "Add a note" heads the
  // list the + waits, and scrolling past that bar brings it back.
  const plus = () => page.evaluate(() => {
    const bar = document.getElementById('capture-bar').getBoundingClientRect();
    return { bar: bar.height > 0 && bar.bottom > 0 && bar.top < innerHeight, plus: document.getElementById('notes-new-note').checkVisibility({ visibilityProperty: true }) };
  });
  const top = await plus();
  if (top.bar === top.plus) findings.push('at the top of Notes the bar and the + are both ' + (top.bar ? 'showing' : 'missing'));
  await page.evaluate(() => document.getElementById('entry-list').lastElementChild.scrollIntoView({ block: 'end', behavior: 'instant' }));
  await page.waitForTimeout(500);
  const down = await plus();
  console.log('top', JSON.stringify(top), 'scrolled', JSON.stringify(down));
  if (down.bar) findings.push('the list is too short to scroll the bar away: seed more notes');
  else if (!down.plus) findings.push('the + does not come back once the bar has scrolled away');
  await page.click(down.plus ? '#notes-new-note' : '#capture-bar');
  await page.waitForTimeout(600);
  // The box is a live editor once mounted, so the active element is its
  // `.cm-content` inside the capture section, or the textarea before that.
  const after = await page.evaluate(() => { const ae = document.activeElement; const inBox = ae && (ae.id === 'entry-content' || (ae.classList.contains('cm-content') && !!ae.closest('#capture'))); return { capture: !document.getElementById('capture').classList.contains('hidden'), focused: inBox, active: ae && ae.tagName + '#' + ae.id + '.' + [...ae.classList].slice(0, 1), fabShown: document.getElementById('notes-new-note').getBoundingClientRect().height > 0 }; });
  console.log('after', JSON.stringify(after));
  if (!after.capture) findings.push('the + did not open Capture');
  if (!after.focused) findings.push('the capture box is not focused, active is ' + after.active);
  if (after.fabShown) findings.push('the + still shows over the Capture box');
  // The Writing Room at 390 (OPEN.md: "Writing Room and table full view at
  // phone width: measure and fix overflow"). The page must not scroll
  // sideways, and the desk's three selects (what to write, tone, length) must
  // each show enough of their value to be read: they sat in one nowrap row
  // at 62px each, the value cut to 16px ("D...", "M...", "M...").
  await page.evaluate(() => showNotesSection('writing-room'));
  await page.waitForTimeout(900);
  const room = await page.evaluate(() => {
    const de = document.documentElement;
    const shown = ['draft-kind', 'draft-tone', 'draft-length'].map((id) => {
      const sel = document.getElementById(id);
      const v = sel.closest('.select-shell')?.querySelector('.select-value');
      return { id, text: (v?.textContent || '').trim(), visible: Math.round(v?.clientWidth || 0), needs: Math.round(v?.scrollWidth || 0) };
    });
    const add = document.getElementById('draft-add-source').getBoundingClientRect();
    return { overflow: de.scrollWidth - de.clientWidth, shown, addRight: Math.round(add.right) };
  });
  console.log('writing room', JSON.stringify(room));
  if (room.overflow > 0) findings.push(`the Writing Room scrolls ${room.overflow}px sideways at 390`);
  for (const s of room.shown) if (s.visible < 48) findings.push(`#${s.id} shows ${s.visible}px of "${s.text}" (needs ${s.needs}) at 390`);
  if (room.addRight > 390) findings.push('Use notes hangs off the right edge at 390');
  await page.evaluate(() => showNotesSection('browse'));
  await page.waitForTimeout(300);
  await page.setViewportSize({ width: 1024, height: 800 });
  await page.waitForTimeout(700);
  const desk = await page.evaluate(() => { const b = document.getElementById('notes-new-note'); return { inDock: !!b.closest('.dock-actions'), filled: !b.classList.contains('ghost'), h: Math.round(b.getBoundingClientRect().height), fab: b.classList.contains('dock-fab') }; });
  console.log('1024', JSON.stringify(desk));
  if (!desk.inDock || desk.fab) findings.push('at 1024 the button is not back in the dock');
  if (!desk.filled) findings.push('the dock primary is not filled');
  if (errors.length) findings.push('page errors: ' + errors.join(' | '));
  console.log(findings.length ? 'FAIL: ' + findings.join('\n  ') : 'PASS: 0 findings');
  await browser.close();
  process.exit(findings.length ? 1 : 0);
})();
