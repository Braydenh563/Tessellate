// A press does its own work first (L-general-12901, tests/test_press_own_work_12901.py). Prints one JSON object.
// Env: BASE (a fresh server), SWEEPS (scratchpad/ui-sweeps).
const { boot } = require(process.env.SWEEPS + '/lib.js');
(async () => {
  const { browser, page } = await boot({ viewport: { width: 1440, height: 900 }, serviceWorkers: 'block' });
  const out = {};
  const frames = (n) => page.evaluate((n) => new Promise((done) => { const next = () => (n-- ? requestAnimationFrame(next) : done()); next(); }), n);
  await page.waitForFunction(() => document.readyState === 'complete' && typeof refreshArtForTheme === 'function' && !document.querySelector('#theme-btn').disabled);
  await page.evaluate(() => {
    const plain = window.requestAnimationFrame.bind(window);
    window.__inFrame = false;
    window.requestAnimationFrame = (job) => plain((at) => { window.__inFrame = true; try { job(at); } finally { window.__inFrame = false; } });
    const art = refreshArtForTheme;
    window.__art = [];
    refreshArtForTheme = (...with_) => { window.__art.push(window.__inFrame); return art(...with_); };
  });
  await page.waitForFunction(() => SURFACES.get('settings')?.tpl);
  out.settingsBefore = await page.evaluate(() => !!document.getElementById('recent-changes-list'));
  await page.click('#theme-btn');
  await page.waitForFunction(() => window.__art.length);
  out.artInFrame = await page.evaluate(() => window.__art);
  //: The change is written down for Settings' list of recent changes, which is where the window was built.
  await page.waitForFunction(() => prefs.json('settingsHistory')?.length);
  await frames(2);
  out.settingsAfter = await page.evaluate(() => !!document.getElementById('recent-changes-list'));

  await page.evaluate(() => openSettingsModal('appearance'));
  await page.waitForFunction(() => document.getElementById('contrast-toggle')?.closest('details'));
  await page.waitForTimeout(800);
  await page.evaluate(() => { let fold = document.getElementById('contrast-toggle').closest('details'); while (fold) { fold.open = true; fold = fold.parentElement.closest('details'); } });
  await page.waitForTimeout(500);
  await page.locator('label:has(#contrast-toggle)').first().click();
  await frames(3);
  //: What is still fading three frames on, the pressed switch and what the pointer is over left out.
  out.fading = await page.evaluate(() => document.getAnimations().filter((one) => one instanceof CSSTransition && /color|shadow|background|border/.test(one.transitionProperty)
    && !document.getElementById('contrast-toggle').closest('label').contains(one.effect.target)).length);
  out.contrast = await page.evaluate(() => document.documentElement.dataset.contrast || '');
  await browser.close();
  console.log(JSON.stringify(out));
})().catch((error) => { console.error(error); process.exit(1); });
