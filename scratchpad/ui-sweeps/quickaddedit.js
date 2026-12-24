// quickaddedit.js sweep (L-ui-modernisation-642): the reminders box's chips
// set by hand. Types "dentist friday 9am", checks one chip per field (no day
// or time twice), edits the day on its chip, adds a repeat and a priority,
// and reads what the save posts (intercepted: nothing is stored). Then the
// row's box at the viewport: no overflow, pencil joined to its chip, targets.
//
//   BASE=http://127.0.0.1:8781 WIDTH=390 THEME=dark node scratchpad/ui-sweeps/quickaddedit.js
const { boot } = require('./lib');
const WIDTH = Number(process.env.WIDTH || 1440);

(async () => {
  const { browser, page } = await boot({ viewport: { width: WIDTH, height: WIDTH < 600 ? 844 : 900 } });
  const out = [];
  const check = (name, ok, detail) => { out.push(ok); console.log(`${ok ? 'PASS' : 'FAIL'} ${name}${detail === undefined ? '' : ' ' + JSON.stringify(detail)}`); };
  let posted = null;
  await page.route('**/reminders', async (route) => {
    if (route.request().method() !== 'POST') return route.continue();
    posted = JSON.parse(route.request().postData());
    await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ id: 1, text: posted.text, due_at: posted.due_at, priority: posted.priority, recurring: posted.recurring, done: false }) });
  });
  await page.evaluate(async () => { await switchTab('reminders'); openReminderCompose(); await ensureModule('quickAdd'); });
  const box = page.locator('#reminder-magic');
  await box.waitFor({ state: 'visible' });
  await box.fill('dentist friday 9am');
  await page.waitForSelector('.qa-chips .qa-chip', { timeout: 10000 });
  await page.waitForTimeout(400);
  const read = () => page.evaluate(() => {
    const row = document.querySelector('#reminder-magic').closest('.dock, form, div').parentElement.querySelector('.qa-chips') || document.querySelector('.qa-chips:not(.hidden)');
    const els = [...row.children].filter((el) => !el.classList.contains('hidden') && !el.classList.contains('qa-ask'));
    return els.map((el) => ({ cls: el.className.replace(/chip-interactive|tag|chip /g, '').trim(), kind: el.dataset.kind || el.dataset.edit || '', value: el.dataset.value || '', words: el.textContent.trim(), box: (({ x, y, width, height }) => ({ x: Math.round(x), y: Math.round(y), w: Math.round(width), h: Math.round(height) }))(el.getBoundingClientRect()) }));
  });
  let chips = await read();
  console.log(JSON.stringify(chips.map((c) => [c.cls, c.kind, c.words, c.value])));
  const fieldsOf = (list) => list.filter((c) => !c.cls.includes('qa-chip-edit')).flatMap((c) => ({ datetime: ['date', 'time'], recurrence: ['recurring'] }[c.kind] || [c.kind]));
  const fields = fieldsOf(chips);
  check('one chip per field', new Set(fields).size === fields.length && ['date', 'time', 'recurring', 'priority'].every((f) => fields.includes(f)), fields);
  const pencil = chips.find((c) => c.cls.includes('qa-chip-edit'));
  const owner = chips[chips.indexOf(pencil) - 1];
  check('pencil joined to its chip', Math.abs(owner.box.x + owner.box.w - pencil.box.x) <= 1 && owner.box.y === pencil.box.y && owner.box.h === pencil.box.h, { gap: pencil.box.x - owner.box.x - owner.box.w, h: [owner.box.h, pencil.box.h] });
  const dateEdit = page.locator('.qa-chip-edit[data-edit~="date"]').first();
  const both = (await dateEdit.getAttribute('data-edit')) === 'date time';
  await dateEdit.click();
  await page.waitForSelector('.timeline-monthpop:not(.hidden)');
  const pop = await page.evaluate(() => { const b = document.querySelector('.timeline-monthpop:not(.hidden)').getBoundingClientRect(); return { left: Math.round(b.left), right: Math.round(b.right), bottom: Math.round(b.bottom), vw: innerWidth, vh: innerHeight }; });
  check('picker inside the viewport', pop.left >= 0 && pop.right <= pop.vw && pop.bottom <= pop.vh, pop);
  const before = await page.locator('.qa-chip-input').inputValue();
  check('editor holds what was read', /^\d{4}-\d{2}-\d{2}/.test(before), before);
  const next = new Date(`${before.slice(0, 10)}T12:00:00`);
  next.setDate(next.getDate() + 1);
  const day = `${next.getFullYear()}-${String(next.getMonth() + 1).padStart(2, '0')}-${String(next.getDate()).padStart(2, '0')}`;
  await page.keyboard.press('ArrowRight');
  await page.keyboard.press('Enter');
  await page.waitForTimeout(200);
  check('a day picked is kept while the panel is open', (await page.locator('.qa-chip-input').inputValue().catch(() => '')).startsWith(day) || !both);
  if (both) { await page.keyboard.press('Escape'); await page.waitForTimeout(100); await page.keyboard.press('Tab'); }
  await page.waitForTimeout(300);
  chips = await read();
  const set = chips.find((c) => c.cls.includes('is-set'));
  check('chip shows the day set by hand', !!set && set.value.startsWith(day), set && [set.words, set.value]);
  check('the picker is gone', (await page.locator('.qa-chip-host').count()) === 0);
  await page.locator('.qa-chip-add[data-edit="recurring"]').click();
  await page.locator('.select-menu:not(.hidden) .select-option', { hasText: 'Weekly' }).click();
  await page.waitForTimeout(150);
  check('focus back on the chip', await page.evaluate(() => document.activeElement?.dataset.edit === 'recurring'));
  await page.locator('.qa-chip-add[data-edit="priority"]').click();
  await page.locator('.select-menu:not(.hidden) .select-option', { hasText: 'High priority' }).click();
  await page.waitForTimeout(150);
  chips = await read();
  console.log(JSON.stringify(chips.map((c) => [c.cls, c.kind, c.words, c.value])));
  const row = await page.evaluate(() => { const r = document.querySelector('.qa-chips:not(.hidden)'); const b = r.getBoundingClientRect(); return { over: r.scrollWidth - r.clientWidth, right: Math.round(b.right), vw: innerWidth }; });
  check('row inside the viewport', row.over <= 0 && row.right <= row.vw, row);
  check('chips at least 24px tall', chips.every((c) => c.box.h >= 24), chips.map((c) => c.box.h));
  await box.focus();
  await page.evaluate(() => magicAddReminder());
  await page.waitForTimeout(600);
  const due = posted && new Date(posted.due_at);
  const dueDay = due && `${due.getFullYear()}-${String(due.getMonth() + 1).padStart(2, '0')}-${String(due.getDate()).padStart(2, '0')}`;
  check('save carries the chips', !!posted && posted.text.toLowerCase() === 'dentist' && dueDay === day && posted.recurring === 'weekly' && posted.priority === 'high', posted);
  check('chips cleared after the save', (await page.locator('.qa-chips:not(.hidden) .qa-chip, .qa-chips:not(.hidden) .qa-chip-add').count()) === 0);
  // A set chip pressed goes back to what was read; Escape leaves the chip as it was.
  await box.fill('call mum friday 9am');
  await page.waitForSelector('.qa-chips .qa-chip', { timeout: 10000 });
  await page.waitForTimeout(400);
  const was = (await read()).filter((c) => !c.cls.includes('qa-chip-edit') && !c.cls.includes('qa-chip-add')).map((c) => c.value);
  await page.locator('.qa-chip-edit').first().click();
  await page.waitForSelector('.timeline-monthpop:not(.hidden)');
  await page.keyboard.press('ArrowRight');
  await page.keyboard.press('Enter');
  await page.keyboard.press('Escape');
  await page.keyboard.press('Escape');
  await page.waitForTimeout(200);
  check('Escape closes the picker', (await page.locator('.qa-chip-host').count()) === 0);
  const after = (await read()).filter((c) => !c.cls.includes('qa-chip-edit') && !c.cls.includes('qa-chip-add')).map((c) => c.value);
  if (WIDTH >= 600) check('Escape keeps the reading', JSON.stringify(was) === JSON.stringify(after), [was, after]);
  await browser.close();
  process.exit(out.every(Boolean) ? 0 : 1);
})().catch((e) => { console.error(e); process.exit(1); });
