// A half-typed change to a reminder outlives a reload (L-general-10100): only the
// boxes that were typed in come back, over whatever the reminder says now.
const { boot, fillLock } = require('./lib.js');
(async () => {
  const { page, browser } = await boot();
  const findings = [];
  page.on('pageerror', (e) => findings.push('page error: ' + String(e).slice(0, 140)));
  await page.waitForTimeout(2000);
  const id = await page.evaluate(async () => (await apiJson('/reminders', { method: 'POST', body: JSON.stringify({ text: 'Boiler check', due_at: new Date(Date.now() + 864e5).toISOString() }) })).id);
  await page.evaluate(() => switchTab('reminders')); await page.waitForTimeout(1500);
  await page.evaluate((one) => { editingReminderId = one; return loadReminders(); }, id);
  await page.waitForSelector('.reminder-edit');
  await page.fill(".reminder-edit [aria-label='Reminder text']", 'Boiler check, ask about the valve');
  // Another window gives it a place meanwhile: a box not typed in shows that.
  await page.evaluate((one) => apiJson(`/reminders/${one}`, { method: 'PUT', body: JSON.stringify({ location: 'Loft' }) }), id);
  await page.reload({ waitUntil: 'domcontentloaded' });
  await page.waitForTimeout(1500);
  if (await page.isVisible('#lock-submit')) await fillLock(page);
  await page.waitForTimeout(2500);
  await page.evaluate(() => switchTab('reminders'));
  await page.waitForSelector('.reminder-edit', { timeout: 8000 }).catch(() => findings.push('the form did not open again'));
  const got = await page.evaluate(() => [...document.querySelectorAll('.reminder-edit input[type=text]')].map((box) => box.value));
  console.log(JSON.stringify(got));
  if (got[0] !== 'Boiler check, ask about the valve') findings.push('the typed text is gone: ' + got[0]);
  if (!got.includes('Loft')) findings.push('a box nobody typed in lost what the reminder says now');
  await page.evaluate((one) => apiJson(`/reminders/${one}`, { method: 'DELETE' }), id);
  console.log(findings.length ? 'FAIL: ' + findings.join('\n  ') : 'PASS: 0 findings');
  await browser.close();
  process.exit(findings.length ? 1 : 0);
})();
