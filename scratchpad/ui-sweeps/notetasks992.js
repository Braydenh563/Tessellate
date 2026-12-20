// L-general-992: the Tasks sub-tab against a real note. Seeds a project note,
// then ticks, adds a sub-task, parks, undoes, and measures the rows.
const {boot} = require('./lib.js');
(async () => {
  const {browser, page} = await boot();
  const errs = [];
  page.on('pageerror', e => errs.push('pageerror: ' + e.message));
  page.on('console', m => { if (m.type() === 'error') errs.push('console: ' + m.text().slice(0,160)); });
  const note = await page.evaluate(() => apiJson('/entries', {method: 'POST', body: JSON.stringify({content: '# Sweep shed\n\n- [ ] Order timber\n  - [ ] Ring the yard\n- [x] Draw the plan\n- [ ] Paint it green #someday'})}));
  await page.click('[data-tab="notes"]'); await page.waitForTimeout(400);
  await page.click('#notes-subtabs [data-section="tasks"]'); await page.waitForTimeout(1500);
  const read = () => page.evaluate(() => {
    const box = (el) => { const r = el.getBoundingClientRect(); return {x: Math.round(r.x), y: Math.round(r.y), w: Math.round(r.width), h: Math.round(r.height)}; };
    const sec = document.getElementById('tasks');
    return {
      hidden: sec.classList.contains('hidden'),
      cards: [...sec.querySelectorAll('.goal-card')].map(c => ({title: c.querySelector('.goal-title')?.textContent, rows: [...c.querySelectorAll('.task-row > .goal-item')].map(r => ({text: r.textContent.trim().slice(0, 60), checked: r.querySelector('input[type=checkbox]')?.checked, ...box(r), indent: Math.round(r.getBoundingClientRect().x - c.getBoundingClientRect().x)}))})),
      dock: box(sec.querySelector('.dock')), list: box(document.getElementById('tasks-list')),
      overflow: document.documentElement.scrollWidth > innerWidth,
      empty: sec.querySelector('.empty-state, .muted')?.textContent?.slice(0, 80),
    };
  });
  const out = {open: await read()};
  // Tick the sub-task; the note changes.
  await page.locator('#tasks').getByRole('checkbox', {name: 'Ring the yard'}).click();
  await page.waitForTimeout(900);
  out.afterTick = (await page.evaluate((id) => apiJson(`/entries/${id}`), note.id)).content;
  out.toast = await page.evaluate(() => [...document.querySelectorAll('.toast')].map(t => t.textContent.slice(0, 80)));
  // Undo puts it back.
  await page.keyboard.press('Control+z'); await page.waitForTimeout(1200);
  out.afterUndo = (await page.evaluate((id) => apiJson(`/entries/${id}`), note.id)).content;
  // Someday and Done filters.
  for (const v of ['someday', 'done', 'open']) {
    await page.selectOption('#tasks-show', v); await page.waitForTimeout(700);
    out['show_' + v] = (await read()).cards.map(c => c.rows.map(r => r.text));
  }
  // Add a task through the card's add line.
  const add = page.locator('#tasks .goal-card .goal-add input').first();
  await add.fill('Buy screws'); await add.press('Enter'); await page.waitForTimeout(900);
  out.afterAdd = (await page.evaluate((id) => apiJson(`/entries/${id}`), note.id)).content;
  // The task menu's items, and Remind me opens the date field recipe.
  await page.locator('#tasks .task-row > .goal-item', {hasText: 'Order timber'}).first().locator('button[aria-haspopup]').first().click();
  await page.waitForTimeout(400);
  out.menu = await page.evaluate(() => [...document.querySelectorAll('[role=menu] [role=menuitem]')].filter(e => e.offsetParent).map(e => e.textContent.trim()));
  await page.locator('[role=menuitem]:visible', {hasText: 'Remind me'}).click(); await page.waitForTimeout(600);
  out.remind = await page.evaluate(() => { const i = document.querySelector('.prompt-card input'); return i ? {type: i.type, cls: i.className, wrapped: i.parentElement.className} : null; });
  await page.evaluate(() => { const i = document.querySelector('.prompt-card input'); const d = new Date(Date.now() + 86400000); d.setSeconds(0, 0); i.value = new Date(d - d.getTimezoneOffset() * 60000).toISOString().slice(0, 16); i.dispatchEvent(new Event('input', {bubbles: true})); });
  await page.locator('.prompt-card button', {hasText: 'Set'}).click(); await page.waitForTimeout(1200);
  out.due = await page.evaluate(() => document.querySelector('#tasks .task-due')?.textContent);
  for (const w of [1440, 820, 390]) { await page.setViewportSize({width: w, height: 900}); await page.waitForTimeout(400); const r = await read(); out['w' + w] = {overflow: r.overflow, dock: r.dock, list: r.list, row0: r.cards[0]?.rows[0]}; }
  out.errs = errs;
  console.log(JSON.stringify(out, null, 1));
  await browser.close();
})().catch(e => { console.error('SWEEP FAILED', e.message.slice(0, 600)); process.exit(1); });
