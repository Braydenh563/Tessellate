// A press on a note card's box is never lost to the list drawing itself again (L-general-6362, tests/test_card_tick_press_6362.py).
// Prints one JSON object. Env: BASE (a fresh server), SWEEPS (scratchpad/ui-sweeps).
const { boot } = require(process.env.SWEEPS + '/lib.js');
(async () => {
  const { browser, page } = await boot({ viewport: { width: 1280, height: 900 }, serviceWorkers: 'block' });
  const out = {};
  const content = 'Card ticks\n\n- [ ] one\n- [ ] two\n- [ ] three';
  const lines = () => page.evaluate(async () => (await apiJson(`/entries/${window.__note}`)).content.split('\n').slice(2).map((l) => l[3] === 'x'));
  let boxes;
  const fresh = async () => {
    await page.evaluate(async (content) => {
      const made = await apiJson('/entries', { method: 'POST', body: JSON.stringify({ content }) });
      window.__note = made.id;
      switchTab('notes'); showNotesSection('browse'); await loadEntries();
    }, content);
    const id = await page.evaluate(() => window.__note);
    const card = page.locator(`#entry-list > li[data-id="${id}"]`);
    boxes = card.locator('.entry-content input');
    await card.waitFor();
    if (await card.locator('.entry-more').isVisible()) await card.locator('.entry-more').click();
    await boxes.nth(2).waitFor();
    await page.waitForFunction((id) => [...document.querySelectorAll(`#entry-list > li[data-id="${id}"] .entry-content input`)].every((b) => !b.disabled), id);
  };
  const settle = () => page.waitForTimeout(700);

  //: The list is drawn again while the key, then the mouse button, is still down on the box.
  for (const way of ['key', 'mouse']) {
    await fresh();
    if (way === 'key') { await boxes.nth(1).focus(); await page.keyboard.down('Space'); } else {
      const at = await boxes.nth(1).boundingBox();
      await page.mouse.move(at.x + at.width / 2, at.y + at.height / 2); await page.mouse.down();
    }
    await page.evaluate(() => { window.__drawn = false; refreshEntries([window.__note]).then(() => { window.__drawn = true; }); });
    await page.waitForTimeout(400);
    const drawnWhileHeld = await page.evaluate(() => window.__drawn);
    if (way === 'key') await page.keyboard.up('Space'); else await page.mouse.up();
    await settle();
    out[way] = { drawnWhileHeld, ticked: await lines(), drawnAfter: await page.evaluate(() => window.__drawn) };
  }

  //: A tick still being saved when the card is drawn again, then another tick on the new card.
  await fresh();
  let release;
  const held = new Promise((r) => { release = r; });
  let first = true;
  await page.route(/\/entries\/\d+$/, async (route) => {
    if (route.request().method() === 'PUT' && first) { first = false; await held; }
    await route.continue();
  });
  await boxes.nth(0).click();
  await page.evaluate(() => refreshEntries([window.__note]));
  await boxes.nth(1).click();
  await page.waitForTimeout(300);
  release();
  await page.waitForTimeout(1200);
  await page.unroute(/\/entries\/\d+$/);
  out.across = { ticked: await lines(), said: await page.evaluate(() => [...document.querySelectorAll('.toast')].map((t) => t.textContent)) };

  //: Undo, with the list's read slow: the card shows it by the time Undo says it is done.
  await fresh();
  await boxes.nth(0).click();
  await page.waitForFunction(() => undoStack.at(-1)?.label?.startsWith('Ticked'));
  await settle();
  await page.route(/\/entries\?ids=/, async (route) => { await new Promise((r) => setTimeout(r, 800)); await route.continue(); });
  await page.evaluate(() => performUndoNow());
  out.undo = { shown: await boxes.evaluateAll((all) => all.map((b) => b.checked)), stored: await lines() };
  //: A row's open menu holds the draw the same way, and many asked meanwhile are one draw once it closes.
  await fresh();
  const row = page.locator(`#entry-list > li[data-id="${await page.evaluate(() => window.__note)}"]`);
  await row.evaluate((li) => { li.dataset.seen = '1'; });
  await row.locator('.entry-actions [aria-haspopup="menu"], [aria-haspopup="menu"]').last().click();
  await row.locator('[aria-haspopup="menu"][aria-expanded="true"]').waitFor();
  await page.evaluate(() => { renderEntries(); renderEntries(); });
  const same = () => row.evaluate((li) => li.dataset.seen === '1');
  out.menu = { keptWhileOpen: await same() };
  await page.keyboard.press('Escape');
  await page.waitForTimeout(300);
  out.menu.drawnOnceClosed = !(await same());

  //: A note new at the top is built with the draw, not a frame later: an empty row that grew moved every row under it.
  out.newTop = await page.evaluate(async () => {
    const made = await apiJson('/entries', { method: 'POST', body: JSON.stringify({ content: 'A new one\n\n- [ ] a' }) });
    await loadEntries();
    return document.querySelector(`#entry-list > li[data-id="${made.id}"]`).childElementCount > 0;
  });
  //: A paragraph a little longer than the preview, fitting its clamp: the card is drawn once, not shrunk by a later read.
  out.drawnOnce = await page.evaluate(async () => {
    const made = await apiJson('/entries', { method: 'POST', body: JSON.stringify({ content: 'Para. ' + 'a fairly ordinary sentence of words. '.repeat(9) }) });
    await loadEntries();
    const card = () => document.querySelector(`#entry-list > li[data-id="${made.id}"]`);
    const seen = () => [card().offsetHeight, Boolean(card().querySelector('.entry-more')?.offsetParent)];
    await new Promise((r) => requestAnimationFrame(() => setTimeout(r)));
    const first = seen();
    await new Promise((r) => setTimeout(r, 1500));
    return { first, later: seen() };
  });
  //: Tidy's offer, arriving while the list is being read, waits until the list is off screen.
  await page.waitForFunction(() => typeof openTidySheet.offer === 'function');
  const top = () => page.evaluate(() => document.querySelector('#entry-list > li[data-id]').getBoundingClientRect().top);
  const offered = () => page.locator('#shelves-offer').count();
  const before = await top();
  await page.evaluate(() => openTidySheet.offer(12));
  out.offer = { movedBy: (await top()) - before, underHand: await offered() };
  await page.evaluate(() => switchTab('dashboard'));
  await page.waitForTimeout(500);
  out.offer.onReturn = await offered();
  //: A phone's chip line is born folded: drawn open, its long suggestions took a row each and folded away a frame later.
  await page.setViewportSize({ width: 390, height: 900 });
  out.phone = await page.evaluate(async () => {
    const made = await apiJson('/entries', { method: 'POST', body: JSON.stringify({ content: 'Phone ' + 'a fairly ordinary sentence of words. '.repeat(9) }) });
    await new Promise((r) => setTimeout(r, 1500));
    switchTab('notes'); showNotesSection('browse'); await loadEntries();
    const meta = () => document.querySelector(`#entry-list > li[data-id="${made.id}"] .entry-meta`);
    const first = meta().offsetHeight;
    await new Promise((r) => setTimeout(r, 1500));
    return { first, later: meta().offsetHeight, offers: meta().querySelectorAll('[data-offer]').length };
  });
  await browser.close();

  //: A phone tap leaves the button `:active` through its own click and nothing fires when that ends: the draw
  //: it asked for waited for the next press, so Back after a note link drew the jump then (L-general-10301).
  const touch = await boot({ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true, serviceWorkers: 'block' });
  await touch.page.evaluate(async () => {
    const make = (content) => apiJson('/entries', { method: 'POST', body: JSON.stringify({ content, defer_filing: true }) });
    await make('Far target note\n\nThe far one.');
    for (let i = 0; i < 20; i += 1) await make(`Between ${i}\n\nSome words for a row, enough to wrap once on a phone screen, row ${i}.`);
    await make('Near source note\n\nSee [[Far target note]] for more.');
    switchTab('notes'); showNotesSection('browse'); await loadEntries();
  });
  await touch.page.locator('#entry-list .wiki-link', { hasText: 'Far target' }).first().tap();
  await touch.page.waitForTimeout(2500);
  out.tap = await touch.page.evaluate(() => {
    const card = [...document.querySelectorAll('#entry-list > li[data-id]')].find((li) => li.querySelector('.entry-content')?.textContent.startsWith('Far target'));
    const box = card?.getBoundingClientRect();
    return { shown: !!box && box.top >= 0 && box.top < window.innerHeight, peek: !!document.querySelector('.citation-peek:not(.hidden)')?.offsetParent };
  });
  console.log(JSON.stringify(out));
  await touch.browser.close();
})().catch((e) => { console.error(e.stack || e); process.exit(1); });
