// The browser half of tests/test_extras_live_c.py: each scenario drives the real app and
// prints one JSON object of measurements. Env: BASE, SWEEPS (scratchpad/ui-sweeps), SCENARIO.
const { boot } = require(process.env.SWEEPS + '/lib.js');

const SCENARIOS = {
  //: L-world-class-939: Escape and Skip while the recovery key is being made.
  async recoveryHold(page) {
    let posted = 0;
    await page.route('**/auth/recovery-key', async (route) => {
      posted += 1;
      await new Promise((r) => setTimeout(r, 1500));
      await route.continue();
    });
    const open = () => page.evaluate(() => document.getElementById('recovery-key-dialog')?.open || false);
    await page.evaluate(() => { offerRecoveryKey('testpassword123'); });
    await page.waitForFunction(() => document.getElementById('recovery-key-dialog')?.open, null, { timeout: 15000 });
    await page.click('#recovery-key-make');
    await page.waitForTimeout(150);
    await page.keyboard.press('Escape');
    await page.waitForTimeout(100);
    const afterEscape = await open();
    await page.evaluate(() => document.getElementById('recovery-key-skip').click());
    await page.evaluate(() => document.querySelector('#recovery-key-dialog [data-close-dialog]').click());
    const afterSkip = await open();
    await page.waitForTimeout(2200);
    const shown = await page.evaluate(() => ({
      open: document.getElementById('recovery-key-dialog').open,
      key: document.getElementById('recovery-key-value').textContent.length,
      toasts: [...document.querySelectorAll('.toast')].map((t) => t.textContent.trim()),
    }));
    // A plain close works again once the request has settled.
    await page.evaluate(() => document.getElementById('recovery-key-done').click());
    const closedAfter = !(await open());
    return { posted, afterEscape, afterSkip, shown, closedAfter };
  },
};

(async () => {
  const { browser, page } = await boot({ viewport: { width: 1440, height: 900 }, serviceWorkers: 'block' });
  await page.waitForTimeout(1500);
  let out;
  try {
    out = await SCENARIOS[process.env.SCENARIO](page);
  } catch (error) {
    out = { error: String(error && error.stack || error).slice(0, 1500) };
  }
  console.log(JSON.stringify(out));
  await browser.close();
})();
