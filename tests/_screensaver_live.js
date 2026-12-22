// The measure behind tests/test_screensaver_1222.py: the screensaver in the real app. Its one record, its start and its
// end (the first press does nothing else), what it never covers, each scene, the wait and the dimming on a made-up clock.
// Prints one JSON object. Env: BASE (the server), SWEEPS (scratchpad/ui-sweeps), PART (which half to run).
const { boot } = require(process.env.SWEEPS + '/lib.js');
const wait = (page, ms) => page.waitForTimeout(ms);
const up = (page) => page.evaluate(() => Boolean(document.querySelector('body > .screensaver')));
const start = async (page, patch = {}) => {
  await page.evaluate(async (p) => { await screensaverDo('reset'); await screensaverDo('set', p); await screensaverDo('start'); }, patch);
  await page.waitForSelector('.screensaver');
  await wait(page, 400);
};

async function presses(out) {
  const { browser, page } = await boot({ viewport: { width: 1440, height: 900 }, serviceWorkers: 'block' });
  // The app open: a box being typed in, its caret and the page's scroll, a button under the pointer.
  await page.evaluate(() => {
    window.heard = [];
    for (const type of ['keydown', 'click', 'pointerdown', 'contextmenu', 'wheel', 'input']) document.addEventListener(type, (e) => heard.push(e.type), true);
  });
  await page.evaluate(() => { const el = document.createElement('textarea'); el.id = 'probe-box'; el.value = 'half a thought'; document.body.append(el); el.focus(); el.setSelectionRange(3, 6); });
  const place = () => page.evaluate(() => { const el = document.activeElement; const sc = [...document.querySelectorAll('*')].filter((n) => n.scrollTop).map((n) => n.scrollTop); return [el.id, el.value, el.selectionStart, el.selectionEnd, scrollY, ...sc]; });
  out.ends = {};
  const ending = async (name, act) => {
    const before = await place();
    await start(page);
    await page.evaluate(() => { heard.length = 0; });
    await act();
    await wait(page, 700);
    out.ends[name] = { gone: !(await up(page)), heard: await page.evaluate(() => heard.slice()), same: JSON.stringify(before) === JSON.stringify(await place()) };
  };
  await ending('key', () => page.keyboard.press('k'));
  await ending('held key', async () => { await page.keyboard.down('j'); await page.keyboard.down('j'); await page.keyboard.down('j'); await page.keyboard.up('j'); });
  await ending('escape', () => page.keyboard.press('Escape'));
  await ending('press', () => page.mouse.click(700, 60));
  await ending('right press', () => page.mouse.click(700, 60, { button: 'right' }));
  await ending('wheel', () => page.mouse.wheel(0, 300));
  await page.keyboard.press('z');
  out.nextKeyTypes = (await place())[1];
  // A small tremor of the mouse does not end it, a real move does.
  await start(page); await wait(page, 1700);
  await page.mouse.move(300, 300); await page.mouse.move(304, 300); await wait(page, 100);
  const tremor = await up(page);
  await page.mouse.move(420, 380, { steps: 4 }); await wait(page, 100);
  out.moves = [tremor, await up(page)];
  // Over an open dialog.
  await page.evaluate(() => { const d = document.createElement('dialog'); d.id = 'probe-dialog'; d.textContent = 'open'; document.body.append(d); d.showModal(); });
  await start(page);
  // A modal dialog leaves the rest of the page out of the hit test, so what is drawn there is asked of the picture.
  const dot = (await page.screenshot({ clip: { x: 0, y: 880, width: 1440, height: 1 } })).length;
  out.overDialog = [await page.evaluate(() => document.querySelector('.screensaver').matches(':popover-open')), dot > 0];
  await page.keyboard.press('Escape'); await wait(page, 300);
  out.dialogStays = await page.evaluate(() => { const d = document.getElementById('probe-dialog'); const open = d.open; d.remove(); return open; });
  // The lock screen: the waking key is not typed into the password.
  await page.evaluate(() => showLockScreen(false)); await wait(page, 500);
  await start(page);
  out.lockInert = await page.evaluate(() => document.getElementById('lock-overlay').inert);
  await page.keyboard.press('k'); await wait(page, 300);
  out.lock = await page.evaluate(() => [Boolean(document.querySelector('.screensaver')), document.getElementById('lock-password').value, document.activeElement.id, document.getElementById('lock-overlay').inert]);
  await page.keyboard.press('a');
  out.lockNext = await page.inputValue('#lock-password');
  await browser.close();
}

async function record(out) {
  const { browser, page } = await boot({ viewport: { width: 1440, height: 900 }, serviceWorkers: 'block' });
  const kept = () => page.evaluate(() => prefs.get('screensaver', null));
  out.usual = await page.evaluate(() => screensaverDo('read'));
  await page.evaluate(() => screensaverDo('set', { wait: 12, scene: 'clock' }));
  out.kept = await kept();
  await page.evaluate(() => screensaverDo('set', { wait: 0, scene: 'nothing', dim: 900, junk: 1 }));
  out.refused = await kept();
  await page.evaluate(() => screensaverDo('set', { wait: 3, scene: 'home' }));
  out.backToUsual = await kept();
  out.old = await page.evaluate(async () => { const all = []; for (const v of ['off', 'still', 'home']) { prefs.set('screensaver', v); const r = await screensaverDo('read'); all.push([v, r.on, r.scene]); } prefs.remove('screensaver'); return all; });
  // Each scene: what is drawn, and no word of the notebook in any.
  await page.evaluate(() => api('/entries', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ content: 'Zebrafish appointment with Marguerite' }) }).catch(() => {}));
  await page.evaluate(() => screensaverDo('set', { scene: 'sky' }));
  await page.waitForFunction(() => prefs.get('screensaver-sky', ''), null, { timeout: 15000 }).catch(() => {});
  out.skyKept = await page.evaluate(() => prefs.get('screensaver-sky', ''));
  out.scenes = {};
  for (const scene of ['home', 'still', 'sky', 'clock']) {
    await start(page, { scene });
    out.scenes[scene] = await page.evaluate(() => {
      const layer = document.querySelector('.screensaver');
      const inside = (sel) => layer.querySelectorAll(sel).length;
      const canvas = layer.querySelector('canvas');
      return { kind: layer.dataset.kind, figures: inside('.nm-figure'), canvas: canvas ? [canvas.width, canvas.height] : null, time: inside('.screensaver-hours'), text: layer.innerText, buddies: document.querySelectorAll('#nm-buddy').length };
    });
    await page.keyboard.press('k'); await wait(page, 200);
    out.scenes[scene].buddiesAfter = await page.evaluate(() => document.querySelectorAll('#nm-buddy').length);
  }
  await page.evaluate(() => screensaverDo('reset'));
  out.skyGone = await page.evaluate(() => prefs.get('screensaver-sky', null));
  await browser.close();
}

async function waits(out) {
  const { browser, page } = await boot({ viewport: { width: 1440, height: 900 }, serviceWorkers: 'block', clock: '2026-12-22T13:00:00' });
  const minutes = async (n) => { await page.clock.fastForward(Math.round(n * 60000)); await wait(page, 500); };
  //: `due`: it should come, so a busy machine is given time to draw it.
  const comes = (due) => (due ? page.waitForSelector('body > .screensaver', { timeout: 10000 }).then(() => true, () => false) : up(page));
  const idle = async (n = 1.1, due = true) => { await minutes(n); const is = await comes(due); if (is) { await page.keyboard.press('k'); await page.clock.fastForward(2000); } return is; };
  await page.evaluate(() => { document.activeElement?.blur?.(); return screensaverDo('arm'); });
  out.openUnasked = await idle(6, false);
  await page.evaluate(() => screensaverDo('set', { where: 'open', wait: 1, dim: 2 }));
  out.openAsked = await idle();
  out.again = await idle();
  out.kept = {};
  const busy = async (name, on, off) => {
    await page.evaluate(on); await page.evaluate(() => screensaverDo('arm'));
    const covered = await idle(1.2, false);
    await page.evaluate(off);
    out.kept[name] = [covered, await idle(2.2)];
  };
  await busy('typing', () => { const t = document.getElementById('question') || document.querySelector('textarea'); const el = document.createElement('textarea'); el.id = 'probe-box'; document.body.append(el); el.value = 'words'; el.focus(); }, () => document.getElementById('probe-box').remove());
  await busy('dialog', () => { const d = document.createElement('dialog'); d.id = 'probe-dialog'; d.textContent = 'x'; document.body.append(d); d.showModal(); }, () => document.getElementById('probe-dialog').remove());
  await busy('timer', async () => { await ensureModule('utilities'); startUtilityTimer(600); }, () => { for (const c of [...utilityOps.clocks]) utilityOps.pause(c); });
  await busy('presentation', () => { const d = document.createElement('div'); d.className = 'wb-presenting'; d.id = 'probe-show'; d.textContent = 'slide'; document.body.append(d); }, () => document.getElementById('probe-show').remove());
  await busy('speech', () => { window.wasSynth = Object.getOwnPropertyDescriptor(window, 'speechSynthesis'); Object.defineProperty(window, 'speechSynthesis', { configurable: true, value: { speaking: true, cancel() {}, getVoices: () => [] } }); }, () => Object.defineProperty(window, 'speechSynthesis', window.wasSynth));
  await busy('recording', async () => { await ensureModule('gestureKit').catch(() => {}); window.wasOn = window.meetingRecordingLive; window.meetingRecordingLive = () => true; }, () => { window.meetingRecordingLive = window.wasOn; });
  // Off is off, and still starts by hand; dimmed after its minutes, nothing moving.
  await page.evaluate(() => screensaverDo('set', { on: false }));
  out.off = await idle(3, false);
  await page.evaluate(() => screensaverDo('start')); await page.clock.fastForward(500); await wait(page, 300);
  out.offByHand = await up(page);
  const state = () => page.evaluate(() => { const l = document.querySelector('.screensaver'); return [l.classList.contains('is-dim'), document.getAnimations().filter((a) => a.playState === 'running' && a.effect?.target && l.contains(a.effect.target) && a.effect.getTiming().iterations === Infinity).length]; });
  // Left alone the companion comes to rest by itself, so its loops are looked for from the start.
  let most = 0;
  for (let i = 0; i < 12 && !most; i += 1) { await page.clock.fastForward(300); await wait(page, 200); most = (await state())[1]; }
  await minutes(1); out.beforeDim = [(await state())[0], most];
  await minutes(1.2); out.afterDim = await state();
  await page.keyboard.press('k'); await page.clock.fastForward(2000);
  // The lock screen: after its wait, as it is made.
  await page.evaluate(() => { screensaverDo('reset'); showLockScreen(false); }); await page.clock.fastForward(20500); await wait(page, 300);
  await minutes(2); out.lockEarly = await up(page);
  await minutes(1.5); out.lockLate = await comes(true);
  await browser.close();
}

async function settings(out) {
  const { browser, page } = await boot({ serviceWorkers: "block" });
  page.setDefaultTimeout(8000);
  await page.evaluate(() => screensaverDo("settings"));
  await page.waitForSelector("#screensaver-preview .screensaver[data-kind='home']");
  const kept = () => page.evaluate(() => prefs.get("screensaver", null));
  const pick = (key, value) => page.evaluate(([k, v]) => {
    const el = document.getElementById(`screensaver-${k}`);
    if (el.type === "checkbox") el.checked = v;
    else el.value = v;
    el.dispatchEvent(new Event("change", { bubbles: true }));
  }, [key, value]);
  const seen = () => page.evaluate(() => ({
    scene: document.getElementById("screensaver-scene").value,
    kind: document.querySelector("#screensaver-preview .screensaver")?.dataset.kind,
    rows: [...document.querySelectorAll("#screensaver-group [data-scenes]")].filter((row) => row.offsetHeight).length,
    waitOff: document.getElementById("screensaver-wait").disabled,
  }));
  out.open = await page.evaluate(() => document.getElementById("screensaver-group").open);
  await page.waitForTimeout(4500);
  out.moving = await page.evaluate(() => document.getAnimations().filter((one) => one.playState === "running" && one.effect?.target?.closest?.("#screensaver-preview")).length);
  await pick("scene", "clock");
  await pick("wait", "999");
  await pick("on", false);
  await page.waitForSelector("#screensaver-preview .screensaver[data-kind='clock']");
  out.kept = await kept();
  out.seen = await seen();
  await page.click("#screensaver-reset");
  await page.waitForSelector("#screensaver-preview .screensaver[data-kind='home']");
  out.reset = [await kept(), await seen()];
  await page.getByRole("button", { name: "Undo" }).last().click();
  await page.waitForSelector("#screensaver-preview .screensaver[data-kind='clock']");
  out.undone = await kept();
  //: A change made elsewhere shows here at once.
  await page.evaluate(() => screensaverDo("set", { scene: "sky", on: true }));
  await page.waitForSelector("#screensaver-preview .screensaver[data-kind='sky']");
  out.elsewhere = await seen();
  await page.evaluate(() => (document.getElementById("screensaver-group").open = false));
  await page.waitForFunction(() => !document.querySelector("#screensaver-preview .screensaver"));
  await page.evaluate(() => (document.getElementById("screensaver-group").open = true));
  await page.click("#screensaver-start");
  out.started = await page.waitForFunction(() => document.querySelector("body > .screensaver")?.dataset.kind === "sky").then(() => true, () => false);
  await browser.close();
}

async function quiet(out) {
  const { browser, page } = await boot({ viewport: { width: 390, height: 844 }, serviceWorkers: 'block', reducedMotion: 'reduce' });
  out.reduced = {};
  for (const scene of ['home', 'sky', 'clock']) {
    await start(page, { scene });
    out.reduced[scene] = await page.evaluate(() => { const l = document.querySelector('.screensaver'); return [l.dataset.kind, document.getAnimations().filter((a) => a.playState === 'running' && l.contains(a.effect?.target)).length, document.documentElement.scrollWidth <= innerWidth && [l, ...l.querySelectorAll('.screensaver-figure, .screensaver-hint, .screensaver-hours')].every((n) => { const b = n.getBoundingClientRect(); return b.left >= 0 && b.right <= innerWidth && b.bottom <= innerHeight; })]; });
    await page.keyboard.press('k'); await wait(page, 200);
  }
  await browser.close();
}

// What a reader and the eye get: the layer's name and focus, the dimmed time's contrast from the pixels, the group's words.
async function seen(out) {
  const { browser, page } = await boot({ viewport: { width: 1440, height: 900 }, serviceWorkers: 'block' });
  page.setDefaultTimeout(8000);
  const contrast = async (sel) => {
    const shot = (await page.locator(sel).screenshot()).toString('base64');
    return page.evaluate(async (data) => {
      const image = new Image(); image.src = `data:image/png;base64,${data}`; await image.decode();
      const c = document.createElement('canvas'); c.width = image.width; c.height = image.height;
      const g = c.getContext('2d'); g.drawImage(image, 0, 0);
      const px = g.getImageData(0, 0, c.width, c.height).data;
      const lin = (v) => ((v /= 255) <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4);
      const all = []; for (let i = 0; i < px.length; i += 4) all.push(0.2126 * lin(px[i]) + 0.7152 * lin(px[i + 1]) + 0.0722 * lin(px[i + 2]));
      const [low, high] = all.reduce(([a, b], v) => [Math.min(a, v), Math.max(b, v)], [1, 0]);
      return [+((high + 0.05) / (low + 0.05)).toFixed(2), +high.toFixed(3)];
    }, shot);
  };
  await start(page);
  out.layer = await page.evaluate(() => { const l = document.querySelector('body > .screensaver'); return [l.getAttribute('role'), l.getAttribute('aria-modal'), l.getAttribute('aria-label'), document.activeElement === l]; });
  await page.keyboard.press('k'); await wait(page, 300);
  out.dimmed = {};
  for (const theme of ['light', 'dark']) for (const colours of ['look', 'night']) for (const scene of ['still', 'sky', 'clock']) {
    await page.evaluate((t) => { applyThemeChoice(t, false); }, theme);
    await start(page, { scene, colours });
    await page.evaluate(() => { const l = document.querySelector('.screensaver'); l.style.setProperty('--ui-slow', '0s'); l.classList.add('is-quiet', 'is-dim'); });
    await wait(page, 200);
    out.dimmed[`${theme} ${colours} ${scene}`] = [await contrast('.screensaver-hours'), await contrast('.screensaver-date')];
    await page.keyboard.press('k'); await wait(page, 200);
  }
  await page.evaluate(() => screensaverDo('set', { on: false }));
  await page.evaluate(() => screensaverDo('settings'));
  await page.waitForSelector('#screensaver-preview .screensaver-hours'); await wait(page, 300);
  out.off = await page.$eval('#screensaver-wait', (el) => getComputedStyle(el).opacity);
  out.date = await page.isVisible('#screensaver-preview .screensaver-date');
  out.wait = await page.$eval('#screensaver-wait', (el) => [el.getAttribute('aria-label'), el.labels[0].textContent, (el.getAttribute('aria-describedby') || '').split(' ').map((id) => document.getElementById(id)?.textContent.trim())]);
  const help = () => page.$eval('#screensaver-help', (el) => el.textContent.replace(/\s+/g, ' '));
  out.help = (await help()).includes(`now with ${await page.evaluate(() => shortcutHint('screensaver'))}`);
  await page.evaluate(() => screensaverDo('set', { on: true, wait: 7 })); await wait(page, 200);
  out.waits = [];
  for (const typed of ['0', '999', '']) {
    await page.fill('#screensaver-wait', typed); await page.locator('#screensaver-wait').blur(); await wait(page, 200);
    out.waits.push([typed, await page.inputValue('#screensaver-wait'), await page.evaluate(() => [...document.querySelectorAll('.toast, #toast')].some((t) => t.textContent.includes('1 to 60 minutes')))]);
  }
  await page.focus('#screensaver-reset'); await page.keyboard.press('Enter'); await wait(page, 500);
  out.focus = await page.evaluate(() => document.activeElement?.id);
  await browser.close();
}

//: Every way in: the shortcut (set, cleared, refused), the palette, Find anything, the lock's menu, the lock screen.
async function doors(out) {
  const { browser, page } = await boot({ viewport: { width: 1440, height: 900 }, serviceWorkers: 'block' });
  page.setDefaultTimeout(8000);
  const started = async () => {
    const it = await page.waitForSelector('body > .screensaver', { timeout: 6000 }).then(() => true, () => false);
    await wait(page, 300);
    await page.keyboard.press('k');
    await wait(page, 400);
    return it && !(await up(page));
  };
  await page.keyboard.press('Alt+Shift+S');
  out.key = await started();
  out.asked = {};
  for (const typed of ['screensaver', 'screen saver', 'lock screen picture', 'Screensaver']) {
    await page.evaluate(() => openPalette());
    await page.waitForSelector('#palette-input');
    await page.fill('#palette-input', typed);
    await wait(page, 500);
    const palette = await page.$$eval('#palette-list [role="option"] .rich-picker-label', (rows) => rows.slice(0, 2).map((row) => row.textContent.trim()));
    await page.keyboard.press('Escape'); await wait(page, 200);
    await page.evaluate(() => openFinder());
    await page.waitForSelector('#finder-input');
    await page.fill('#finder-input', typed);
    await wait(page, 1500);
    const finder = await page.$$eval('#finder-results button', (rows) => rows.slice(0, 2).map((row) => row.innerText.split('\n')[0].trim()));
    out.asked[typed] = [palette, finder];
    if (typed === 'lock screen picture') { await page.locator('#finder-results button').first().click(); out.finder = await started(); }
    else { await page.keyboard.press('Escape'); await wait(page, 200); }
  }
  await page.evaluate(() => openPalette());
  await page.fill('#palette-input', 'screensaver'); await wait(page, 400);
  await page.keyboard.press('Enter');
  out.palette = await started();
  // The lock's own menu, by the right button and by the keyboard's menu key; the button shows once there is a password.
  await page.evaluate(() => document.getElementById('lock-btn').classList.remove('hidden'));
  await page.click('#lock-btn', { button: 'right' });
  const items = page.locator('body > .action-menu:not(.hidden) .menu-item');
  await items.nth(1).waitFor(); out.menu = await items.allInnerTexts();
  await items.nth(1).click();
  out.menuStarts = await started();
  out.menuFocus = await page.evaluate(() => document.activeElement?.id);
  await page.click('#lock-btn', { button: 'right' });
  await items.nth(2).click();
  out.menuSettings = await page.waitForSelector("#screensaver-preview .screensaver").then(() => true, () => false);
  // The lock screen's own button; a setup or a prompt has none.
  await page.evaluate(() => { closeSettingsModal?.(); showLockScreen(true); }); await wait(page, 300);
  out.setup = await page.isVisible('#lock-screensaver');
  await page.evaluate(() => showLockScreen(false)); await wait(page, 300);
  //: The shortcut answers there too, from the password box, and types nothing in it; a second press only ends it.
  await page.focus('#lock-password'); await page.keyboard.press('Alt+Shift+S');
  out.lockKey = [await started(), await page.inputValue('#lock-password')];
  await page.keyboard.press('Alt+Shift+S'); await page.waitForSelector('body > .screensaver'); await wait(page, 400);
  await page.keyboard.press('Alt+Shift+S'); await wait(page, 900);
  out.twice = await up(page);
  await page.click('#lock-screensaver');
  out.lock = await started();
  out.lockFocus = await page.evaluate(() => document.activeElement?.id);
  await page.setViewportSize({ width: 390, height: 844 }); await wait(page, 300);
  out.lockFits = await page.evaluate(() => { const b = document.getElementById('lock-screensaver').getBoundingClientRect(); return [b.left >= 0 && b.right <= innerWidth && b.bottom <= innerHeight, Math.round(b.height)]; });
  await page.evaluate(() => document.getElementById('lock-overlay').classList.add('hidden')); await wait(page, 300);
  await page.click('#header-more button');
  await page.locator('.action-menu:not(.hidden) .menu-item', { hasText: 'Start screensaver' }).click();
  out.phone = await started();
  await browser.close();
}

//: Said in Chat: a start happens at once; a change waits for Confirm, is kept in the one record, and Undo puts it back.
async function chat(out) {
  const { browser, page } = await boot({ viewport: { width: 1440, height: 900 }, serviceWorkers: 'block' });
  page.setDefaultTimeout(12000);
  await page.evaluate(() => switchTab('chat'));
  await wait(page, 800);
  const say = async (words) => { await page.fill('#chat-input', words); await page.keyboard.press('Enter'); };
  const kept = () => page.evaluate(async () => { const rec = await screensaverDo('read'); return [rec.on, rec.wait, rec.scene]; });
  const press = async (label) => { await page.locator('.tool-confirm button:visible', { hasText: label }).last().click(); await wait(page, 900); };
  await say('start the screensaver');
  out.starts = await page.waitForSelector('body > .screensaver').then(() => true, () => false);
  await wait(page, 400);
  await page.keyboard.press('k');
  await wait(page, 500);
  out.ended = !(await up(page)) && (await page.inputValue('#chat-input')) === '';
  await say('wait ten minutes');
  await page.waitForSelector('.tool-confirm button');
  out.asks = await kept();
  await press('Confirm');
  out.wait = await kept();
  await say('turn the screensaver off');
  await wait(page, 1500);
  await press('Confirm');
  out.off = await kept();
  await press('Undo');
  out.undone = await kept();
  await browser.close();
}

//: The companion home between two things: it is at rest, so nothing of it runs or is drawn, whatever "Motion at rest" says.
async function rest(out) {
  const { browser, page } = await boot({ viewport: { width: 1440, height: 900 }, serviceWorkers: 'block' });
  await page.evaluate(() => { prefs.set('avatar-buddy-rest', 'always'); let at = 0; Math.random = () => [0.1, 0.9, 0.5, 0.7, 0.3][at++ % 5]; });
  await start(page, { moves: 'usual' });
  const acts = () => page.evaluate(() => /nmb-(walking|act-)/.test(document.getElementById('nm-buddy').className));
  out.acts = await page.waitForFunction(() => /nmb-(walking|act-)/.test(document.getElementById('nm-buddy').className), null, { timeout: 12000 }).then(() => true, () => false);
  out.rests = await page.waitForFunction(() => !/nmb-(walking|act-)/.test(document.getElementById('nm-buddy').className) && !document.getAnimations().some((one) => one.playState === 'running' && one.effect?.target?.closest?.('body > .screensaver')), null, { timeout: 30000, polling: 500 }).then(() => true, () => false);
  await wait(page, 2500);
  const cdp = await page.context().newCDPSession(page);
  await cdp.send('Performance.enable');
  const count = async () => Object.fromEntries((await cdp.send('Performance.getMetrics')).metrics.map((one) => [one.name, one.value]));
  await page.evaluate(() => { window.writes = 0; new MutationObserver((all) => (writes += all.length)).observe(document.querySelector('body > .screensaver'), { subtree: true, attributes: true, childList: true }); });
  const from = await count();
  await wait(page, 5000);
  const to = await count();
  out.writes = await page.evaluate(() => writes);
  out.acting = await acts();
  out.busy = Math.round((to.TaskDuration - from.TaskDuration) / (to.Timestamp - from.Timestamp) * 1000) / 10;
  await page.keyboard.press('k'); await wait(page, 400);
  out.shedAfter = await page.evaluate(() => Boolean(atlasTailCalm.rest.shed));
  await browser.close();
}

(async () => {
  const out = {};
  await { presses, record, waits, quiet, seen, settings, doors, chat, rest }[process.env.PART](out);
  console.log(JSON.stringify(out));
})().catch((error) => { console.error(error); process.exit(1); });
