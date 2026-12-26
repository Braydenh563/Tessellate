// What tests/test_background_view_1223.py reads: the screensaver changing scene while it runs, and the background seen
// by itself. PART is "first", "turns" or "view". Prints one JSON object. Env: BASE (the server), SWEEPS (scratchpad/ui-sweeps).
const { boot } = require(process.env.SWEEPS + '/lib.js');
const wait = (page, ms) => page.waitForTimeout(ms);

//: The password is made once, before two pages open side by side: the one that lost that race was locked.
const first = async () => (await boot()).browser.close();

async function turns(out) {
  const { browser, page } = await boot({ viewport: { width: 960, height: 600 }, serviceWorkers: 'block', clock: '2026-12-23T13:00:00' });
  await page.waitForFunction(() => typeof screensaverDo === 'function' && typeof revealFeature === 'function', null, { timeout: 60000 });
  await page.evaluate(() => { navigator.getBattery = async () => ({ charging: window.plugged !== false }); });
  const kind = () => page.evaluate(() => document.querySelector('body > .screensaver')?.dataset.kind || '');
  const minutes = async (n, changes = true) => {
    const was = await kind();
    await page.clock.fastForward(n * 60000);
    //: The fade and the new scene's paint are in real time under the made-up clock, which goes on by itself.
    await page.waitForFunction((was) => { const l = document.querySelector('body > .screensaver'); return l && l.dataset.kind !== was && l.dataset.ready && !l.matches('.is-changing'); }, was, { timeout: changes ? 9000 : 1500 }).catch(() => {});
    return kind();
  };
  const begin = async (patch, scene = '') => {
    await page.evaluate(async ([p, scene]) => { await screensaverDo('reset'); await screensaverDo('set', p); await screensaverDo('start', scene); }, [patch, scene]);
    await page.waitForSelector('body > .screensaver[data-ready]', { timeout: 20000 });
  };
  const end = async () => { await page.keyboard.press('k'); await page.clock.fastForward(3000); };
  const many = { shuffle: true, mix: 'moon faces wash year', dim: 0, on: false }; // `on: false`: nothing but `begin` starts it, a lock screen that comes up as the clock jumps included
  out.usual = await page.evaluate(async () => (await screensaverDo('reset'), (await screensaverDo('read')).each));
  await begin({ ...many, each: 2 });
  out.seen = [await kind()];
  for (let i = 0; i < 5; i += 1) out.seen.push(await minutes(2.05));
  out.left = await page.evaluate(() => { const l = document.querySelector('body > .screensaver'); return [l.querySelectorAll('.screensaver-view').length, l.querySelectorAll('.screensaver-hint').length, l.querySelectorAll('canvas').length <= 3]; });
  await end();
  out.ended = [await kind(), (await page.clock.fastForward(5 * 60000), await wait(page, 300), await kind())];
  await begin({ ...many, each: 0 }); let was = await kind();
  out.never = (await minutes(6, false)) === was; await end();
  await begin({ each: 1, dim: 0, on: false, scene: 'moon' }); out.unshuffled = await minutes(3, false); await end();
  await begin({ ...many, each: 1 }, 'leaf'); out.named = await minutes(3, false); await end();
  await begin({ ...many, mix: 'moon', each: 1, scene: 'faces' }); out.one = [await kind(), await minutes(3, false)]; await end();
  await begin({ ...many, dim: 1, each: 2 }); was = await kind();
  out.dimmed = (await minutes(5, false)) === was; await end();
  await begin({ ...many, mix: 'wash relief', saverScene: 'year', each: 1 });
  await page.evaluate(() => { window.plugged = false; });
  out.battery = await minutes(1.1); await end();
  await page.evaluate(() => { window.plugged = true; return screensaverDo('reset'); });
  await browser.close();
}

//: What is on the screen besides the background, by hit test and by being seen.
//: The bottom bar stays (the owner, 2026-12-23: "hide all the ui except the bottom bar"), and so does what the companion is painted from.
const others = (page) => page.evaluate(() => {
  const own = (el) => el.closest('.bg-art-canvas, body > .screensaver, #status-bar, #nm-buddy, .atl-defs');
  const seen = [...document.body.querySelectorAll('*')].filter((el) => !own(el) && el.checkVisibility({ visibilityProperty: true }) && el.getClientRects().length);
  const free = [...document.body.children].filter((el) => !own(el) && !el.inert && !/^(SCRIPT|STYLE|TEMPLATE|LINK)$/.test(el.tagName));
  return [seen.length, free.length];
});

async function view(out) {
  const { browser, page } = await boot({ viewport: { width: 1280, height: 800 }, serviceWorkers: 'block' });
  await page.waitForFunction(() => typeof screensaverDo === 'function' && typeof revealFeature === 'function', null, { timeout: 60000 });
  const up = () => page.evaluate(() => Boolean(document.querySelector('body > .screensaver')));
  await page.evaluate(() => { for (const key of ['bg-turn', 'bg-mix']) prefs.remove(key); prefs.set('bgArt', 'off'); applyAppearance(); });
  //: The page's own colour, with nothing animated over it, is a background too.
  await page.evaluate(() => { prefs.set('page-bg', '#d8e6d0'); applyAppearance(); return screensaverDo('view'); }); await wait(page, 500);
  out.pageOwn = [await up(), (await others(page))[0], await page.evaluate(() => document.querySelectorAll('.bg-art-canvas').length)];
  await page.keyboard.press('Escape'); await wait(page, 300);
  await page.evaluate(() => { prefs.remove('page-bg'); applyAppearance(); });
  await page.evaluate(() => screensaverDo('view'));
  await page.waitForFunction(() => /turn it on/i.test([...document.querySelectorAll('.toast')].map((t) => t.textContent).join()), null, { timeout: 8000 }).catch(() => {});
  out.off = [await up(), await page.evaluate(() => [...document.querySelectorAll('.toast')].some((t) => /background is off/i.test(t.textContent) && /turn it on/i.test(t.textContent)))];
  await page.evaluate(() => [...document.querySelectorAll('.toast button')].find((b) => /turn it on/i.test(b.textContent)).click());
  await page.waitForSelector('body > .screensaver', { timeout: 10000 }).catch(() => {});
  out.turnedOn = [await up(), await page.evaluate(() => bgArtOn())];
  await page.keyboard.press('Escape'); await wait(page, 300);

  await page.evaluate(() => { prefs.set('bg-style', 'waves'); prefs.set('bg-intensity', '30'); applyAppearance(); startBgArt(); });
  await page.waitForSelector('.bg-art-canvas');
  //: A page scrolled part way, a dialog open over it, the caret in a box in the dialog.
  await page.evaluate(() => {
    const long = Object.assign(document.createElement('div'), { id: 'probe-long' }); long.style.cssText = 'height:200px;overflow:auto';
    //: The height is set on the object: the page's policy refuses a style written in markup, and nothing scrolled.
    const tall = Object.assign(document.createElement('p'), { textContent: 'long' }); tall.style.height = '900px';
    long.append(tall); document.querySelector('main').prepend(long); long.scrollTop = 130;
    const d = document.createElement('dialog'); d.id = 'probe-dialog'; d.innerHTML = '<input id="probe-box" value="half a thought">'; document.body.append(d); d.showModal();
    const box = document.getElementById('probe-box'); box.focus(); box.setSelectionRange(3, 6);
  });
  const state = () => page.evaluate(() => { const b = document.getElementById('probe-box'); return JSON.stringify([document.activeElement.id, b.selectionStart, b.selectionEnd, b.value, document.getElementById('probe-long').scrollTop, document.getElementById('probe-dialog').open, document.querySelectorAll('body > [inert]').length, document.documentElement.className, getComputedStyle(document.querySelector('.bg-art-canvas')).opacity]); });
  //: The background has faded in: its opacity part way there is not what it comes back to.
  await page.waitForFunction(() => [...document.querySelectorAll('.bg-art-canvas')].every((c) => !c.getAnimations().some((one) => one.playState === 'running')));
  const before = await state();
  out.start = JSON.parse(before).slice(0, 6);
  await page.keyboard.press('Alt+Shift+W'); await wait(page, 700);
  out.up = await up();
  out.others = await others(page);
  out.strength = await page.evaluate(() => [...document.querySelectorAll('.bg-art-canvas')].map((el) => getComputedStyle(el).opacity));
  out.says = await page.evaluate(() => { const l = document.querySelector('body > .screensaver'); return [l.getAttribute('role'), l.getAttribute('aria-label'), l.querySelector('[role=status]').textContent, getComputedStyle(l).backgroundColor]; });
  await wait(page, 1700); await page.mouse.move(200, 200); await page.mouse.move(600, 500, { steps: 4 }); await wait(page, 100);
  out.mouseStays = await up();
  await page.evaluate(() => { toast('Said meanwhile.'); }); await wait(page, 300);
  out.toastHidden = (await others(page))[0];
  const life = await page.evaluate(() => TOAST_LIFE_MS); await wait(page, life + 600);
  await page.keyboard.press('Escape'); await wait(page, 400);
  const after = await state();
  if (after !== before) out.changed = [before, after];
  out.back = [await up(), after === before, await page.evaluate(() => { const t = [...document.querySelectorAll('.toast')].find((one) => one.textContent.includes('Said meanwhile.')); return Boolean(t?.checkVisibility({ visibilityProperty: true })); })];
  await page.evaluate(() => document.getElementById('probe-dialog').remove());
  await page.waitForFunction(() => ![...document.querySelectorAll('.toast')].some((t) => t.textContent.includes('Said meanwhile.')), null, { timeout: life + 4000 }).then(() => { out.toastGoes = true; }, () => { out.toastGoes = false; });

  out.ends = {};
  for (const [name, act] of [['key', () => page.keyboard.press('x')], ['press', () => page.mouse.click(400, 300)], ['back', () => page.evaluate(() => screensaverDo('end'))]]) {
    await page.evaluate(() => screensaverDo('view')); await wait(page, 200);
    const was = await up(); out.focused = await page.evaluate(() => document.activeElement === document.querySelector('body > .screensaver')); await act(); await wait(page, 500);
    out.ends[name] = [was, await up(), (await page.evaluate(() => document.querySelectorAll('body > [inert]').length))];
  }
  //: The button in Settings, pressed; Settings is still there after.
  await page.evaluate(() => revealFeature('set-background')); await page.waitForSelector('#bg-view', { state: 'visible', timeout: 10000 }).catch(() => {});
  out.room = await page.evaluate(() => { const box = document.getElementById('bg-art-style'); return box.scrollHeight - box.clientHeight; });
  await page.click('#bg-view'); await wait(page, 500);
  out.button = [await up(), (await others(page))[0]];
  await page.keyboard.press('Escape'); await wait(page, 400);
  out.settingsStays = await page.evaluate(() => document.getElementById('bg-view').checkVisibility({ visibilityProperty: true }) && document.activeElement.id);
  //: Nobody touches the app while they look, so the background's own "nobody is here" rest is put off.
  out.kept = await page.evaluate(async () => {
    let heard = 0; addEventListener('background-watched', () => { heard += 1; });
    await screensaverDo('view'); await new Promise((go) => setTimeout(go, 100)); await screensaverDo('end');
    return heard > 0;
  });
  await browser.close();
}

(async () => {
  const out = {};
  await { first, turns, view }[process.env.PART](out);
  console.log(JSON.stringify(out));
})().catch((err) => { console.error(err); process.exit(1); });
