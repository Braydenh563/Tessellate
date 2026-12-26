// L-chat-8401: a real press on each Copy on the Statistics page (a counted list's sentence, an ask's answer) puts the shown
// words on the clipboard and says so.  BASE=http://127.0.0.1:8781 node statscopy.js
const { boot } = require('./lib.js');
(async () => {
  const { page, browser } = await boot({ viewport: { width: 1440, height: 900 }, permissions: ['clipboard-read', 'clipboard-write'] });
  const out = [];
  const press = async (name, button, shown) => {
    const said = (await page.locator(shown).first().innerText()).trim();
    await page.evaluate(() => navigator.clipboard.writeText('before'));
    await page.locator(button).first().click({ timeout: 5000 });
    await page.waitForTimeout(400);
    const got = (await page.evaluate(() => navigator.clipboard.readText())).trim();
    const toast = await page.evaluate(() => [...document.querySelectorAll('.toast, #toast, [role=status]')].map((n) => n.textContent.trim()).filter((t) => /copied/i.test(t))[0] || '');
    const same = got.replace(/\s+/g, ' ') === said.replace(/\s+/g, ' ');
    out.push({ name, ok: same && !!toast, said: said.slice(0, 80), got: got.slice(0, 80), toast });
  };
  await page.waitForTimeout(1500);
  await page.evaluate(() => ensureModule('statistics').then(() => openStatistics()));
  await page.waitForSelector('#stats-ask-input', { timeout: 10000 });
  await page.fill('#stats-ask-input', 'how many notes do I have');
  await page.press('#stats-ask-input', 'Enter');
  await page.waitForSelector('.stats-turn-text', { timeout: 20000 });
  await press('the answer', '.stats-turn [aria-label="Copy this answer"]', '.stats-turn-text');
  await page.locator('.stats-lead button, .stats-figure, .stats-turn-acts button').first().click({ timeout: 5000 });
  const copy = '.stats-card [title="Copy this sentence"], .stats-card [data-tooltip="Copy this sentence"], .stats-card button:has-text("Copy"):not(.icon-only)';
  await page.waitForSelector(copy, { timeout: 10000 });
  const said = await page.evaluate(() => document.querySelector('.stats-list-said, .stats-said')?.className || '');
  await press('the list', copy, said ? `.${said.split(' ')[0]}` : '.stats-list-said');
  for (const row of out) console.log(row.ok ? 'PASS' : 'FAIL', JSON.stringify(row));
  await browser.close();
  process.exit(out.length === 2 && out.every((r) => r.ok) ? 0 : 1);
})().catch((e) => { console.error(String(e).slice(0, 600)); process.exit(1); });
