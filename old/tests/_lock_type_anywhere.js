// Driver for tests/test_lock_type_anywhere_l572.py: keys pressed on the body of the lock screen land in the password field.
const { chromium } = require('playwright');
(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage({ serviceWorkers: 'block' });
  await page.goto(process.env.BASE + '/', { waitUntil: 'domcontentloaded' });
  await page.waitForSelector('#lock-overlay:not(.hidden)');
  await page.waitForTimeout(800);
  const out = {};
  await page.evaluate(() => document.activeElement.blur());
  await page.mouse.click(4, 4);
  await page.keyboard.type('hunter2');
  out.typed = await page.inputValue('#lock-password');
  await page.fill('#lock-password', '');
  await page.evaluate(() => document.activeElement.blur());
  await page.mouse.click(4, 4);
  await page.keyboard.press('Control+a');
  await page.keyboard.press('Tab');
  out.chord = await page.inputValue('#lock-password');
  out.tabFocus = await page.evaluate(() => document.activeElement.id);
  console.log(JSON.stringify(out));
  await browser.close();
})();
