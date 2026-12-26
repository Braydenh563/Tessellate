// The random name buttons (name-maker.js; L-general-8500): each pressed twice in the real Settings, its field read, its box
// measured beside the field, and the profile name read back from the server; then Undo of a typed name.
//   W=1440,390 THEME=dark SHOT=<dir> node scratchpad/ui-sweeps/namemaker.js
const { boot, setBuddy } = require('./lib.js');
(async () => {
  let bad = 0;
  for (const w of (process.env.W || '1440,390').split(',').map(Number)) {
    const { browser, page } = await boot({ viewport: { width: w, height: 860 }, ...(w < 600 ? { hasTouch: true, isMobile: true } : {}) });
    await setBuddy(page, 'custom');
    for (const [section, field, button] of [['preferences', 'pref-display-name', 'pref-display-name-random'], ['appearance', 'avatar-buddy-name', 'avatar-buddy-name-random'], ['appearance', 'avatar-buddy-preset-name', 'avatar-buddy-preset-random'], ['personas', 'persona-name', 'persona-name-random']]) {
      await page.evaluate((s) => openSettingsModal(s), section);
      await page.waitForSelector(`#${button}`, { state: 'attached', timeout: 15000 });
      await page.evaluate((id) => { for (let d = document.getElementById(id).closest('details'); d; d = d.parentElement.closest('details')) d.open = true; }, button);
      await page.locator(`#${button}`).scrollIntoViewIfNeeded();
      await page.fill(`#${field}`, 'Typed by hand');
      //: Saved first: Undo goes back to the last name kept.
      await page.waitForTimeout(field === 'pref-display-name' ? 3000 : 400);
      const names = [];
      for (let i = 0; i < 2; i += 1) {
        await page.locator(`#${button}`).focus();
        await page.keyboard.press('Enter');
        await page.waitForTimeout(500);
        names.push(await page.inputValue(`#${field}`));
      }
      const box = await page.evaluate(([f, b]) => {
        const [a, c] = [f, b].map((id) => document.getElementById(id).getBoundingClientRect());
        return { field: [Math.round(a.width), Math.round(a.height)], button: [Math.round(c.width), Math.round(c.height)], gap: Math.round(c.left - a.right), level: Math.round(Math.abs(a.top + a.height / 2 - c.top - c.height / 2)), off: c.right > innerWidth };
      }, [field, button]);
      //: Ours, or the profile name's own save (it comes a moment later).
      await page.waitForTimeout(field === 'pref-display-name' ? 2500 : 0);
      await page.evaluate(() => [...document.querySelectorAll('.toast')].filter((t) => /Typed by hand” is now|Name: Typed by hand to/.test(t.innerText)).map((t) => [...t.querySelectorAll('button')].find((b) => b.textContent.trim() === 'Undo')).filter(Boolean).pop()?.click());
      await page.waitForTimeout(1200);
      const back = await page.inputValue(`#${field}`);
      const ok = names[0] !== names[1] && names[0] !== 'Typed by hand' && back === 'Typed by hand' && box.level <= 1 && !box.off;
      if (!ok) bad += 1;
      console.log(w, field, ok ? 'ok' : 'BAD', JSON.stringify({ names, back, ...box }));
      if (process.env.SHOT) await page.screenshot({ path: `${process.env.SHOT}/name-${field}-${w}-${process.env.THEME || 'light'}.png` });
    }
    await page.click('#avatar-buddy-name-random', { force: true }).catch(() => {});
    await browser.close();
  }
  process.exit(bad ? 1 : 0);
})();
