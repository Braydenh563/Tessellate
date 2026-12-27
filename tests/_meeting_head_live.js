// The measure behind tests/test_meeting_head_1226.py: a meeting's sheet opened before any note list is read (the
// Dashboard) is headed by the meeting's title, and Date and people opens. Env: BASE, SWEEPS, THEME, W.
const { boot } = require(process.env.SWEEPS + '/lib.js');
(async () => {
  const width = Number(process.env.W || 1440);
  const phone = width < 600;
  const { browser, page } = await boot({ viewport: { width, height: phone ? 844 : 900 }, hasTouch: phone, isMobile: phone });
  const press = async (locator) => (phone ? locator.tap() : (await locator.focus(), page.keyboard.press('Enter')));
  const id = await page.evaluate(async () => (await apiJson('/meetings', { method: 'POST', body: JSON.stringify({ title: 'Harbour planning', attendees: [] }) })).id);
  await page.evaluate((note) => {
    switchTab('dashboard');
    allEntries.length = 0; // as on a start on the Dashboard: the note list is not read yet
    return openMeetingSheet(note);
  }, id);
  const sheet = page.locator('[role="dialog"]').filter({ has: page.locator('.meeting-actions-list') });
  await sheet.waitFor({ timeout: 30000 });
  const out = { heading: (await sheet.locator('h2, h3').first().textContent()).trim() };
  await press(sheet.getByRole('button', { name: /Date and people/ }));
  const properties = page.locator('[role="dialog"]:visible').filter({ hasText: /propert/i });
  out.properties = await properties.first().waitFor({ timeout: 30000 }).then(() => true, () => false);
  console.log(JSON.stringify(out));
  await browser.close();
})();
