// INBOX 430: the companion shows and hides from anywhere: Ctrl+Shift+Y and
// Quick find. Starts with Atlas on, presses the chord (gone), again (back as
// Atlas), then runs Quick find's row, whose label says which it will do
// ("Hide companion" while it is out). Then the chord typed in the
// note box (it still answers, and types nothing), the toast after a rebind
// naming the new chord, and a locked notebook (the chord does nothing).
// Exits 1 if any step leaves the companion in the wrong state.
const { boot } = require('./lib.js');

(async () => {
  const { browser, page } = await boot({ viewport: { width: 1440, height: 900 } });
  const errors = [];
  page.on('pageerror', (e) => errors.push(e.message));
  await page.evaluate(() => { const b = $('avatar-buddy'); b.value = 'atlas'; b.dispatchEvent(new Event('change', { bubbles: true })); });
  await page.waitForTimeout(1500);
  const shown = () => page.evaluate(() => !!document.getElementById('nm-buddy') && localStorage.getItem('avatar-buddy') !== 'off');
  const steps = [];
  steps.push(['start', await shown(), true]);
  await page.mouse.click(700, 450);
  await page.keyboard.press('Control+Shift+Y');
  await page.waitForTimeout(600);
  steps.push(['chord hides', await shown(), false]);
  await page.keyboard.press('Control+Shift+Y');
  await page.waitForTimeout(1200);
  steps.push(['chord shows', await shown(), true]);
  steps.push(['same one back', await page.evaluate(() => localStorage.getItem('avatar-buddy')), 'atlas']);
  // Quick find's command row, by each of its two chords (one box).
  const rowText = () => page.evaluate(() => [...document.querySelectorAll('#finder-results [role="option"]')].map((el) => el.textContent.replace(/\s+/g, ' ').trim()).find((t) => /(Hide|Show) companion/.test(t)) || '');
  for (const [chord, word, after] of [['Control+K', 'Hide', false], ['Control+P', 'Show', true]]) {
    await page.keyboard.press(chord);
    await page.waitForSelector('#finder-input');
    await page.fill('#finder-input', `${word.toLowerCase()} companion`);
    await page.waitForTimeout(800);
    steps.push([`${chord} says ${word.toLowerCase()}`, (await rowText()).includes(`${word} companion`), true]);
    await page.keyboard.press('Enter');
    await page.waitForTimeout(1200);
    steps.push([`${chord} row ${word.toLowerCase()}s`, await shown(), after]);
    await page.keyboard.press('Escape');
    await page.waitForTimeout(300);
  }
  // While typing in a text box: a chord still answers (the dispatcher's
  // chorded branch runs in text fields), and types nothing. A box of its
  // own, so the step does not depend on which composer is open or enabled.
  await page.keyboard.press('Escape');
  await page.evaluate(() => { const t = document.createElement('textarea'); t.id = 'probe-box'; t.style.position = 'fixed'; t.style.left = '200px'; t.style.top = '300px'; t.style.zIndex = '99'; document.body.appendChild(t); t.focus(); });
  await page.keyboard.type('abc');
  await page.keyboard.press('Control+Shift+Y');
  await page.waitForTimeout(700);
  steps.push(['chord while typing hides', await shown(), false]);
  steps.push(['text box untouched', await page.evaluate(() => document.getElementById('probe-box').value), 'abc']);
  await page.evaluate(() => document.getElementById('probe-box').remove());
  // Rebound: the chord that answers and the toast both follow.
  await page.evaluate(() => { shortcuts.toggleCompanion.keys = 'Alt+Shift+9'; });
  await page.keyboard.press('Control+Shift+Y');
  await page.waitForTimeout(500);
  steps.push(['old chord does nothing once rebound', await shown(), false]);
  await page.keyboard.press('Alt+Shift+9');
  await page.waitForTimeout(1200);
  steps.push(['new chord shows', await shown(), true]);
  //: The hide says it through `toastAction` (a Show it button beside the line), so both are listened to.
  await page.evaluate(() => {
    window.__said = [];
    for (const name of ['toast', 'toastAction']) {
      const was = window[name];
      window[name] = Object.assign((m, ...rest) => { window.__said.push(m); return was(m, ...rest); }, was);
    }
  });
  await page.keyboard.press('Alt+Shift+9');
  await page.waitForTimeout(500);
  steps.push(['new chord hides', await shown(), false]);
  const said = await page.evaluate(() => window.__said.join(' | '));
  console.log('said:', said);
  steps.push(['toast names the new chord', /Alt\+Shift\+9/.test(said) && !/Ctrl\+Shift\+Y/.test(said), true]);
  await page.evaluate(() => { shortcuts.toggleCompanion.keys = 'Ctrl+Shift+Y'; });
  // Locked: no chord answers.
  await page.evaluate(() => lockNow());
  await page.waitForTimeout(800);
  await page.keyboard.press('Control+Shift+Y');
  await page.waitForTimeout(800);
  steps.push(['locked, the chord does nothing', await shown(), false]);
  let bad = errors.length > 0;
  for (const [name, got, want] of steps) {
    const ok = got === want;
    if (!ok) bad = true;
    console.log(`${ok ? 'ok  ' : 'FAIL'} ${name}: ${got}`);
  }
  if (errors.length) console.log('errors:', errors.join(' | '));
  console.log(bad ? 'FAIL' : 'PASS');
  process.exitCode = bad ? 1 : 0;
  await browser.close();
})();
