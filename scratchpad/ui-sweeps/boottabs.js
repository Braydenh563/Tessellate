// Reopen the app on each tab: the tab you left is the tab the app boots into,
// so a surface built during boot runs before the later scripts have set their
// constants. Chat as the last tab threw "Cannot access 'PHONE_TABS' before
// initialization" (phone-shell.js, 2026-12-06 AI audit row 1), and the tab
// bar and Ctrl+K were dead after it. Per tab: open it, reload, count page
// errors, then check a tab button still switches. Exits 1 on any failure.
//   BASE=http://127.0.0.1:8781 node scratchpad/ui-sweeps/boottabs.js
const { boot } = require('./lib.js');

const TABS = ['dashboard', 'notes', 'library', 'chat', 'graph', 'timeline', 'reminders'];
const PW = 'testpassword123';

(async () => {
  const { browser, page } = await boot();
  const errors = [];
  page.on('pageerror', (e) => errors.push(e.message));
  let bad = 0;
  for (const tab of TABS) {
    await page.evaluate((t) => window.switchTab?.(t), tab).catch((e) => errors.push(String(e.message).split('\n')[0]));
    await page.waitForTimeout(800);
    const before = errors.splice(0);
    if (before.length) console.log(`     opening ${tab} threw: ${before[0]}`);
    await page.reload({ waitUntil: 'domcontentloaded' });
    await page.waitForTimeout(1500);
    if (await page.locator('#lock-password').isVisible().catch(() => false)) {
      await page.fill('#lock-password', PW);
      await page.click('#lock-submit');
      await page.waitForTimeout(2000);
    }
    const other = tab === 'notes' ? 'dashboard' : 'notes';
    await page.locator(`#tab-btn-${other}`).click({ timeout: 5000 }).catch(() => {});
    await page.waitForTimeout(600);
    const switched = await page.evaluate((o) => location.hash.includes(o) || !!document.querySelector(`#tab-btn-${o}[aria-selected="true"]`), other);
    const ok = before.length === 0 && errors.length === 0 && switched;
    if (!ok) bad++;
    console.log(`${ok ? 'OK  ' : 'FAIL'} reopen on ${tab}: page errors ${errors.length}${errors.length ? ` (${errors[0]})` : ''}, tab bar ${switched ? 'works' : 'dead'}`);
  }
  console.log(`${TABS.length - bad} ok, ${bad} failed`);
  await browser.close();
  process.exit(bad ? 1 : 0);
})();
