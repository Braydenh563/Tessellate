// The measure behind tests/test_pastday_counts_1226.py. STEP=write makes six notes; STEP=look opens the large sky, moves
// the slider to each day asked and prints the words drawn under the two categories. Env: BASE, SWEEPS, STEP, THEME, W.
const { boot } = require(process.env.SWEEPS + '/lib.js');
(async () => {
  const width = Number(process.env.W || 1440);
  const { browser, page } = await boot({ viewport: { width, height: width < 600 ? 844 : 900 }, hasTouch: width < 600 });
  await page.addInitScript(() => {
    window.drawn = [];
    const fill = CanvasRenderingContext2D.prototype.fillText;
    CanvasRenderingContext2D.prototype.fillText = function (text, ...rest) {
      window.drawn.push(String(text));
      return fill.call(this, text, ...rest);
    };
  });
  if (process.env.STEP === 'write') {
    await page.evaluate(async () => {
      for (let i = 0; i < 6; i += 1) await apiJson('/entries', { method: 'POST', body: JSON.stringify({ content: `Sky note ${i}` }) });
      switchTab('dashboard');
      const layout = dashLayout();
      if (!layout.order.includes('art')) layout.order.unshift('art');
      layout.hidden = layout.hidden.filter((hidden) => hidden !== 'art');
      await saveDashLayout(layout);
    });
    console.log('{}');
  } else {
    await page.reload({ waitUntil: 'domcontentloaded' });
    await page.fill('#lock-password', 'testpassword123').catch(() => {});
    await page.click('#lock-submit').catch(() => {});
    await page.waitForTimeout(1500);
    await page.evaluate(() => switchTab('dashboard'));
    await page.waitForSelector('.art-holder canvas', { timeout: 30000 });
    await page.locator('[data-widget="art"]').getByRole('button', { name: 'Larger view' }).click();
    const range = page.locator('input[type="range"]:visible').last();
    await range.waitFor({ timeout: 30000 });
    await page.waitForTimeout(1500);
    const last = Number(await range.getAttribute('max'));
    const out = { last, days: {} };
    for (const ago of [9, 5, 0]) {
      await page.evaluate(() => { window.drawn = []; });
      await range.evaluate((input, day) => { input.value = String(day); input.dispatchEvent(new Event('input', { bubbles: true })); }, last - ago);
      await page.waitForTimeout(700);
      //: A sign is two fills, its name and then its count.
      out.days[ago] = await page.evaluate(() => [...new Set(window.drawn.map((text, i) => (/^(Garden|Work)$/.test(text) ? `${text} ${(/^  \d+\+?$/.test(window.drawn[i + 1]) ? window.drawn[i + 1].trim() : '')}`.trim() : '')).filter(Boolean))].sort());
    }
    console.log(JSON.stringify(out));
  }
  await browser.close();
})();
