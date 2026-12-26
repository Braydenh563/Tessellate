// Scrolling with the keys (INBOX 426 u: "keeps scroll jumping me between
// sections"). A section is chosen with the pointer, as a person does, then
// the reading keys are pressed: ArrowDown, PageDown, Space, ArrowUp. The
// pane must scroll and nothing else may change: not the section, not the
// tab, not where the page was.
//
//   BASE=http://127.0.0.1:8793 node scratchpad/ui-sweeps/keyscroll.js
//
// MODE=wheel (INBOX 460, was scrolljump.js): seeds 300 notes, then 250 wheel
// steps of 40px down and up on the Notes scroller, counting steps that move
// more than 6px off their delta.
//   MODE=wheel BASE=http://127.0.0.1:8830 node scratchpad/ui-sweeps/keyscroll.js
const { boot } = require('./lib.js');

async function wheelJumps() {
  const { browser, page } = await boot({ viewport: { width: 1440, height: 900 } });
  await page.evaluate(async () => {
    const words = 'alpha beta gamma delta epsilon zeta eta theta iota kappa lambda mu'.split(' ');
    for (let i = 0; i < 300; i++) {
      const n = 1 + (i * 7) % 9;
      const body = Array.from({ length: n }, (_, k) => `Line ${k} of note ${i}: ` + words.slice(0, 3 + (i + k) % 9).join(' ')).join('\n');
      await apiJson('/entries', { method: 'POST', body: JSON.stringify({ content: (i % 3 ? `# Note ${i}\n\n` : '') + body, defer_filing: true }) });
    }
  });
  await page.evaluate(() => { switchTab('notes'); return loadEntries(); }); await page.waitForTimeout(2500);
  const info = await page.evaluate(() => { const l = document.getElementById('entry-list'); let s = l; while (s && !(s.scrollHeight > s.clientHeight + 5 && /auto|scroll/.test(getComputedStyle(s).overflowY))) s = s.parentElement; window.__sc = s || document.scrollingElement; return { scroller: (s && (s.id || s.className)) || 'document', rows: l.children.length }; });
  console.log(JSON.stringify(info));
  await page.mouse.move(800, 500);
  const run = async (dir, steps) => { let jumps = []; for (let i = 0; i < steps; i++) { const a = await page.evaluate(() => window.__sc.scrollTop); await page.mouse.wheel(0, dir * 40); await page.waitForTimeout(30); const b = await page.evaluate(() => window.__sc.scrollTop); const d = b - a; if (Math.abs(d - dir * 40) > 6 && !(dir < 0 && b === 0)) jumps.push(Math.round(d)); } return jumps; };
  const down = await run(1, 250); const up = await run(-1, 250);
  console.log('down: off-by>6px steps', down.length, JSON.stringify(down.slice(0, 15)));
  console.log('up:   off-by>6px steps', up.length, JSON.stringify(up.slice(0, 15)));
  await browser.close();
}


async function state(page) {
  return page.evaluate(() => {
    const pane = document.querySelector('#settings-modal .modal-content');
    const open = document.getElementById('settings-modal')?.checkVisibility();
    const tab = document.querySelector('#tab-bar button.active')?.dataset.tab;
    const section = document.querySelector('#settings-nav button.active')?.dataset.section;
    // The page's scroller: the pane, or on a tab the largest region of it
    // that has been scrolled (whichever one the keys should be moving).
    let top = 0;
    if (open) top = pane.scrollTop;
    else {
      const page = document.getElementById(`tab-${tab}`);
      for (const el of [page, ...page.querySelectorAll('*')]) top = Math.max(top, el.scrollTop);
    }
    return { open, tab, section, top: Math.round(top), focus: document.activeElement?.id || document.activeElement?.className?.toString().split(' ')[0] || document.activeElement?.tagName };
  });
}

if (process.env.MODE === 'wheel') wheelJumps(); else (async () => {
  const { browser, page } = await boot({ viewport: { width: 1440, height: 900 } });
  let bad = 0;
  // Settings: the section picked in the nav with the pointer.
  await page.evaluate(() => openSettingsModal('models'));
  await page.waitForTimeout(1200);
  //: INBOX 467 (the owner, after 426 u): a pointer click keeps the focus in the nav, so Up and Down walk the
  //: sections there and Page Down reads the pane from the list; a click in the pane gives it the reading keys.
  for (const section of ['appearance', 'general']) {
    await page.click(`#settings-nav button[data-section="${section}"]`);
    await page.waitForTimeout(800);
    const s0 = await state(page);
    await page.keyboard.press('PageDown');
    await page.waitForTimeout(350);
    const fromList = await state(page);
    await page.keyboard.press('ArrowDown');
    await page.waitForTimeout(500);
    const walked = await state(page);
    await page.keyboard.press('ArrowUp');
    await page.waitForTimeout(800);
    const back = await state(page);
    const listOk = fromList.section === section && fromList.top > s0.top && walked.section !== section && back.section === section;
    if (!listOk) bad++;
    console.log(`${listOk ? 'ok  ' : 'FAIL'} settings ${section} nav (focus ${s0.focus}) PageDown:${fromList.section}@${fromList.top} ArrowDown:${walked.section} ArrowUp:${back.section}`);
    //: Then into the pane: a click on its title, which takes no action.
    await page.evaluate(() => { const p = document.querySelector('#settings-modal .modal-content'); p.scrollTop = 0; });
    const title = await page.$(`#settings-${section} h3`);
    const tb = title && await title.boundingBox();
    await page.mouse.click(tb ? tb.x + tb.width + 40 : 900, tb ? tb.y + tb.height / 2 : 200);
    await page.waitForTimeout(350);
    const p0 = await state(page);
    const trail = [];
    for (const key of ['ArrowDown', 'ArrowDown', 'ArrowDown', 'PageDown', 'Space', 'ArrowUp']) {
      await page.keyboard.press(key);
      await page.waitForTimeout(350);
      const s = await state(page);
      trail.push(`${key}:${s.section}@${s.top}`);
    }
    const p1 = await state(page);
    const wrong = p1.section !== section || p1.top === p0.top;
    if (wrong) bad++;
    console.log(`${wrong ? 'FAIL' : 'ok  '} settings ${section} pane (focus ${p0.focus}) ${trail.join(' ')}`);
  }
  await page.keyboard.press('Escape');
  await page.waitForTimeout(500);
  for (const tab of (process.env.TABS || 'dashboard,notes,library,timeline').split(',')) {
    await page.click(`#tab-bar button[data-tab="${tab}"]`);
    await page.waitForTimeout(1500);
    const s0 = await state(page);
    const trail = [];
    for (const key of ['ArrowDown', 'ArrowDown', 'PageDown', 'Space', 'End', 'ArrowUp', 'Home']) {
      await page.keyboard.press(key);
      await page.waitForTimeout(350);
      const s = await state(page);
      trail.push(`${key}:${s.tab}@${s.top}`);
    }
    const s1 = await state(page);
    const wrong = s1.tab !== tab || (s0.scrollable && !trail.some((x) => !x.endsWith('@0')));
    if (wrong) bad++;
    console.log(`${wrong ? 'FAIL' : 'ok  '} ${tab} (focus ${s0.focus}) ${trail.join(' ')}`);
  }
  console.log(bad ? `${bad} failing` : 'keys scroll');
  await browser.close();
})();
