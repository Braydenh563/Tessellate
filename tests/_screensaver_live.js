// The measure behind tests/test_screensaver_1222.py: the screensaver in the real app. Its one record, its start and its
// end (the first press does nothing else), what it never covers, each scene, the wait and the dimming on a made-up clock.
// Prints one JSON object. Env: BASE (the server), SWEEPS (scratchpad/ui-sweeps), PART (which half to run).
const { boot } = require(process.env.SWEEPS + '/lib.js');
const wait = (page, ms) => page.waitForTimeout(ms);
const up = (page) => page.evaluate(() => Boolean(document.querySelector('body > .screensaver')));
const start = async (page, patch = {}) => {
  await page.evaluate(async (p) => { await screensaverDo('reset'); await screensaverDo('set', p); await screensaverDo('start'); }, patch);
  //: No handle on the layer (`waitForSelector` keeps one): held from here, no start's nodes could ever go.
  await page.waitForFunction(() => !!document.querySelector('.screensaver'));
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
  // "Lock when it starts" and the shortcut: the notebook locks, and the scene plays over the lock (the owner,
  // 2026-12-24: "it just skips the screensaver and locks the notebook"). The lock reloads the page.
  await page.fill('#lock-password', 'testpassword123'); await page.click('#lock-submit'); await wait(page, 3500);
  await page.evaluate(() => { screensaverDo('set', { lock: true, scene: 'clock' }); });
  await page.keyboard.press('Alt+Shift+S');
  await wait(page, 6000);
  out.lockFirst = await page.evaluate(() => [Boolean(document.querySelector('.screensaver')), !document.getElementById('lock-overlay').classList.contains('hidden')]);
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
  for (const scene of await page.evaluate(() => screensaverScenes.map((one) => one.id))) {
    await start(page, { scene });
    await page.waitForSelector('body > .screensaver[data-ready]', { timeout: 20000 });
    out.scenes[scene] = await page.evaluate(() => {
      const layer = document.querySelector('.screensaver');
      const inside = (sel) => layer.querySelectorAll(sel).length;
      const canvas = layer.querySelector('canvas');
      return { kind: layer.dataset.kind, figures: inside('.nm-figure'), canvas: Boolean(canvas), time: inside('.screensaver-hours'), logo: inside('.screensaver-mark'), text: layer.innerText, buddies: document.querySelectorAll('#nm-buddy').length };
    });
    await page.keyboard.press('k'); await wait(page, 200);
    out.scenes[scene].buddiesAfter = await page.evaluate(() => document.querySelectorAll('#nm-buddy').length);
  }
  await start(page, { scene: 'clock', time: false, logo: false });
  out.bare = await page.evaluate(() => ['.screensaver-mark', '.screensaver-hours'].map((sel) => document.querySelectorAll(`body > .screensaver ${sel}`).length));
  await page.keyboard.press('k'); await wait(page, 200);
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
    scene: document.querySelector("#screensaver-scene [aria-checked=true]").dataset.scene,
    kind: document.querySelector("#screensaver-preview .screensaver")?.dataset.kind,
    rows: [...document.querySelectorAll("#screensaver-group [data-own]")].filter((row) => row.offsetHeight).length,
    waitOff: document.getElementById("screensaver-wait").disabled,
  }));
  out.open = await page.evaluate(() => document.getElementById("screensaver-group").open);
  const frames = () => page.evaluate(() => screensaverScene.now?.pace.frames);
  const goes = async (ms) => { const from = await frames(); await wait(page, ms); return (await frames()) > from; };
  await page.waitForSelector("#screensaver-preview .screensaver[data-ready]");
  await page.locator("#screensaver-preview").scrollIntoViewIfNeeded();
  await page.waitForFunction(() => screensaverScene.now?.pace.frames > 3);
  await page.locator("#screensaver-saverScene").scrollIntoViewIfNeeded(); await wait(page, 600);
  out.moves = [await goes(900)];
  await page.locator("#screensaver-preview").scrollIntoViewIfNeeded(); await wait(page, 600);
  out.moves.unshift(await goes(1500));
  out.offered = await page.evaluate(() => [[...document.querySelectorAll("#screensaver-scene .screensaver-pick-card")].map((one) => one.dataset.scene), screensaverScenes.map((one) => one.id)]);
  //: At each width, how far the preview lies over its own line of words and the buttons, which stand under it or beside it.
  out.over = [];
  for (const [width, height] of [[2560, 1440], [390, 844], [1440, 900]]) {
    await page.setViewportSize({ width, height });
    await page.evaluate(() => document.getElementById("screensaver-group").scrollIntoView({ block: "start" })); await wait(page, 500);
    out.over.push(await page.evaluate(() => { const box = (id) => document.getElementById(id).getBoundingClientRect(); const shown = box("screensaver-preview"); return Math.round(Math.max(...["screensaver-says", "screensaver-start"].map((id) => Math.min(shown.bottom - box(id).top, shown.right - box(id).left)))); }));
  }
  //: The arrow keys go along the scenes, and each is chosen as it is come to.
  await page.focus("#screensaver-scene [aria-checked=true]");
  await page.keyboard.press("ArrowRight"); await wait(page, 300);
  out.arrow = [(await seen()).scene, await page.evaluate(() => document.activeElement.dataset.scene)];
  await page.click("#screensaver-scene [data-scene=clock]");
  await pick("wait", "999");
  await pick("on", false);
  await page.waitForSelector("#screensaver-preview .screensaver[data-kind='clock']");
  out.kept = await kept();
  out.seen = await seen();
  await page.click("#screensaver-reset"); // which asks what to keep since 2026-12-26: everything is ticked
  await page.click(".confirm-overlay .confirm-actions button.danger");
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
  for (const scene of await page.evaluate(async () => { await screensaverDo('read'); return screensaverScenes.map((one) => one.id); })) {
    await start(page, { scene });
    await page.waitForSelector('body > .screensaver[data-ready]', { timeout: 20000 });
    out.reduced[scene] = await page.evaluate(async () => {
      const l = document.querySelector('body > .screensaver');
      // A clock draws itself once as the minute turns: the half second watched is not that one.
      const left = 60000 - (Date.now() % 60000);
      if (left < 2500) await new Promise((go) => setTimeout(go, left + 1500));
      const from = screensaverScene.now.pace.frames;
      await new Promise((go) => setTimeout(go, 500));
      const running = document.getAnimations().filter((a) => a.playState === 'running' && l.contains(a.effect?.target))
        .map((a) => `${a.effect.target.className} ${a.transitionProperty || a.animationName || ''}`).join();
      const fits = [l, ...l.querySelectorAll('.screensaver-hint, .screensaver-hours, .screensaver-mark')].every((n) => { const b = n.getBoundingClientRect(); return b.left >= 0 && b.right <= innerWidth && b.bottom <= innerHeight; });
      return [l.dataset.kind, running, screensaverScene.now.pace.frames - from, document.documentElement.scrollWidth <= innerWidth && fits];
    });
    await page.keyboard.press('k'); await wait(page, 200);
  }
  await browser.close();
}

// The time's contrast from the pixels, as it stands and dimmed. In three runs side by side, a third of the scenes each.
async function read(out, third) {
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
  //: The time and the date; a clock face and a year ring draw their own, on their own ground.
  const both = async () => {
    const all = [];
    for (const one of ['.screensaver-hours', '.screensaver-date']) {
      let least = [21, 0]; // of several lines, the one that reads worst
      for (let i = 0; i < await page.locator(one).count(); i += 1) if (await page.locator(one).nth(i).isVisible()) { const [ratio, high] = await contrast(`${one} >> nth=${i}`); least = [Math.min(least[0], ratio), Math.max(least[1], high)]; }
      all.push(least);
    }
    return all;
  };
  await start(page); await page.keyboard.press('k'); await wait(page, 300);
  out.dimmed = {};
  //: The time as it is read, and dimmed, over every scene by day and by night.
  out.read = {};
  const all = await page.evaluate(() => screensaverScenes.flatMap(({ id, own }) => (own.includes('hour') ? ['day', 'dusk', 'night'] : ['auto']).map((hour) => [id, hour])));
  for (const [scene, hour] of all.filter((_, i) => i % 3 === third)) {
    await start(page, { scene, hour });
    await page.waitForSelector('body > .screensaver[data-ready]', { timeout: 20000 });
    await page.evaluate(() => document.querySelectorAll('.screensaver-view').forEach((v) => v.style.setProperty('transition', 'none')));
    const name = `${scene} ${hour}`;
    //: A saver's time fades out and in as the minute turns (3 s in all): both readings are taken between two turns.
    const into = await page.evaluate(() => Date.now() % 60000);
    await wait(page, into > 54000 ? 64000 - into : Math.max(250, 4000 - into));
    out.read[name] = await both();
    await page.evaluate(() => { const l = document.querySelector('.screensaver'); l.style.setProperty('--ui-slow', '0s'); l.classList.add('is-quiet', 'is-dim'); });
    await wait(page, 200);
    out.dimmed[name] = await both();
    await page.keyboard.press('k'); await wait(page, 200);
  }
  await browser.close();
}

// What a reader gets: the layer's name and focus, the group's words.
async function seen(out) {
  const { browser, page } = await boot({ viewport: { width: 1440, height: 900 }, serviceWorkers: 'block' });
  page.setDefaultTimeout(8000);
  await start(page);
  out.layer = await page.evaluate(() => { const l = document.querySelector('body > .screensaver'); return [l.getAttribute('role'), l.getAttribute('aria-modal'), l.getAttribute('aria-label'), document.activeElement === l]; });
  await page.keyboard.press('k'); await wait(page, 300);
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
  await page.focus('#screensaver-reset'); await page.keyboard.press('Enter'); // which asks what to keep since 2026-12-26
  await page.focus('.confirm-overlay button.danger'); await page.keyboard.press('Enter'); await wait(page, 500);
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
    //: Both doors open the one box; the palette's is still what the Ctrl+K chord and the menus call.
    await page.evaluate(() => openPalette());
    await page.waitForSelector('#finder-input');
    await page.fill('#finder-input', typed);
    await wait(page, 1500);
    const palette = await page.$$eval('#finder-results .finder-row-title', (rows) => rows.slice(0, 2).map((row) => row.textContent.trim()));
    await page.keyboard.press('Escape'); await wait(page, 200);
    await page.evaluate(() => openFinder());
    await page.waitForSelector('#finder-input');
    await page.fill('#finder-input', typed);
    await wait(page, 1500);
    const finder = await page.$$eval('#finder-results .finder-row-title', (rows) => rows.slice(0, 2).map((row) => row.textContent.trim()));
    out.asked[typed] = [palette, finder];
    if (typed === 'lock screen picture') { await page.locator('#finder-results button').first().click(); out.finder = await started(); }
    else { await page.keyboard.press('Escape'); await wait(page, 200); }
  }
  await page.evaluate(() => openPalette());
  await page.fill('#finder-input', 'screensaver'); await wait(page, 1500);
  await page.keyboard.press('Enter');
  out.palette = await started();
  // The lock's own menu, by the right button and by the keyboard's menu key; the button shows once there is a password.
  await page.evaluate(() => document.getElementById('lock-btn').classList.remove('hidden'));
  await page.click('#lock-btn', { button: 'right' });
  const items = page.locator('body > .action-menu:not(.hidden) .menu-item:visible');
  await items.nth(1).waitFor(); out.menu = await items.allInnerTexts();
  await items.nth(1).click();
  out.menuStarts = await started();
  out.menuFocus = await page.evaluate(() => document.activeElement?.id);
  await page.click('#lock-btn', { button: 'right' });
  await items.nth(2).click();
  const named = page.locator('body > .action-menu:not(.hidden) .menu-item', { hasText: 'Dark room' });
  out.menuScene = await named.click().then(() => page.waitForSelector('body > .screensaver[data-kind=dim]')).then(() => true, () => false);
  await wait(page, 300); await page.keyboard.press('k'); await wait(page, 500);
  out.menuKept = await page.evaluate(() => prefs.get('screensaver', null));
  await page.click('#lock-btn', { button: 'right' });
  await items.nth(3).click();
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
  await say('start the dark room screensaver');
  out.named = await page.waitForSelector('body > .screensaver[data-kind=dim]').then(() => true, () => false);
  await wait(page, 400);
  await page.keyboard.press('k');
  await wait(page, 500);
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

//: A scene that runs all night: nothing is drawn while the window is hidden, a lost context comes back, and it draws without one.
async function rest(out) {
  const { browser, page } = await boot({ viewport: { width: 960, height: 600 }, serviceWorkers: 'block' });
  out.errors = [];
  page.on('pageerror', (error) => out.errors.push(error.message));
  const frames = () => page.evaluate(() => screensaverScene.now.pace.frames);
  const goes = async (ms) => { const from = await frames(); await wait(page, ms); return (await frames()) - from; };
  const hide = (is) => page.evaluate((v) => { Object.defineProperty(document, 'hidden', { configurable: true, get: () => v }); document.dispatchEvent(new Event('visibilitychange')); }, is);
  //: How many different colours a small reading of the picture has: a blank one has one.
  const colours = () => page.evaluate(() => new Promise((go) => {
    const kit = screensaverScene.now;
    kit.read = () => {
      const c = document.createElement('canvas'); [c.width, c.height] = [24, 14];
      const g = c.getContext('2d'); g.drawImage(kit.back.canvas || kit.view.querySelector('canvas'), 0, 0, 24, 14);
      const px = g.getImageData(0, 0, 24, 14).data; const all = new Set();
      for (let i = 0; i < px.length; i += 4) all.add(`${px[i] >> 3} ${px[i + 1] >> 3} ${px[i + 2] >> 3}`);
      go(all.size);
    };
  }));
  const ready = () => page.waitForSelector('body > .screensaver[data-ready]', { timeout: 20000 });
  await start(page, { scene: 'lake' }); await ready(); await wait(page, 500);
  out.runs = await goes(1500);
  await hide(true); await wait(page, 200);
  out.hidden = await goes(1500);
  await hide(false); await wait(page, 200);
  out.back = await goes(1500);
  out.drawn = await colours();
  await page.evaluate(() => { const kit = screensaverScene.now; window.lose = kit.back.gl?.getExtension('WEBGL_lose_context'); lose?.loseContext(); });
  await wait(page, 400);
  out.lost = await goes(500);
  await page.evaluate(() => window.lose?.restoreContext());
  await page.waitForFunction((n) => screensaverScene.now.pace.frames > n, (await frames()) + 3, { timeout: 15000 }).catch(() => {});
  out.found = await colours();
  //: Both contexts gone and back one after the other: not a frame, asked for or not, until the second one's pictures are there.
  out.both = await page.evaluate(async () => {
    const kit = screensaverScene.now;
    if (!kit.front.gl) return null;
    const wait = (ms) => new Promise((go) => setTimeout(go, ms));
    const [back, front] = [kit.back, kit.front].map((stage) => stage.gl.getExtension('WEBGL_lose_context'));
    back.loseContext(); front.loseContext();
    await wait(400);
    const [from, seen] = [kit.pace.frames, []];
    back.restoreContext(); await wait(700);
    seen.push(kit.pace.frames - from);
    let early = 0;
    const real = kit.place.frame;
    kit.place.frame = (...given) => { if (kit.remaking) early += 1; return real(...given); };
    front.restoreContext();
    for (let i = 0; i < 100 && kit.pace.frames - from < 4; i += 1) { if (kit.remaking) kit.once(); await wait(60); }
    return [...seen, early, kit.pace.frames - from >= 4];
  });
  await page.keyboard.press('k'); await wait(page, 400);
  out.canvases = await page.evaluate(() => document.querySelectorAll('.screensaver canvas').length);
  //: What five starts leave behind, once the scene's own pictures are made: nodes and listeners after a collection.
  const cdp = await page.context().newCDPSession(page);
  const left = async () => {
    await wait(page, 700);
    await cdp.send('HeapProfiler.collectGarbage'); await cdp.send('HeapProfiler.collectGarbage');
    const got = await cdp.send('Memory.getDOMCounters');
    return [got.nodes, got.jsEventListeners];
  };
  const up = async () => {
    await start(page, { scene: 'night' });
    await page.waitForFunction(() => !!document.querySelector('body > .screensaver[data-ready]'));
    await wait(page, 500);
    //: Until its figure has dozed off (2 s without input), as one on a screen left alone has: the press that ends the
    //: screensaver is swallowed, so nothing woke it, and each start kept its nodes. A quick machine never got that far.
    await page.waitForFunction(() => atlasTailCalm.rest.wake.size > 0, null, { timeout: 8000 }).catch(() => {});
    await page.keyboard.press('k'); await wait(page, 200);
  };
  //: What every start adds, not what the app adds meanwhile: with no start at all it loads its own parts for the first
  //: forty seconds, 10,000 nodes in lumps, and on a busy machine for longer than nine starts took (L-general-10851). A
  //: start that leaves something leaves the same each time, so: until three in a row agree, and the most of the three.
  //: Never that steady in 24, the third lowest of them all.
  const counts = [];
  const added = () => counts.slice(1).map((n, i) => [n[0] - counts[i][0], n[1] - counts[i][1]]);
  const steady = () => {
    const three = added().slice(1).slice(-3);
    return three.length === 3 && [10, 2].every((by, k) => Math.max(...three.map((n) => n[k])) - Math.min(...three.map((n) => n[k])) <= by) && three;
  };
  while (!steady() && counts.length < 24) { await up(); counts.push(await left()); }
  const three = steady();
  out.left = [0, 1].map((k) => (three ? Math.max(...three.map((n) => n[k])) : added().map((n) => n[k]).sort((x, y) => x - y)[2]));
  out.starts = counts.length;
  out.flat = {};
  await page.evaluate(() => { screensaverScene.flat = true; });
  for (const id of await page.evaluate(() => screensaverScenes.filter((one) => one.group !== 'saver').map((one) => one.id))) {
    await start(page, { scene: id }); await ready(); await wait(page, 300);
    out.flat[id] = await Promise.race([colours(), wait(page, 5000).then(() => 0)]);
    await page.keyboard.press('k'); await wait(page, 200);
  }
  await browser.close();
}

// On a phone, by night: where the companion is in the view over a made-up minute, and the ink and shade of the time.
async function phone(out) {
  const { browser, page } = await boot({ viewport: { width: 390, height: 844 }, serviceWorkers: 'block' });
  for (const scene of ['home', 'lake', 'night', 'sky', 'deep', 'tiles', 'paper']) {
    await start(page, { scene, hour: 'night' });
    await page.waitForSelector('body > .screensaver[data-ready]', { timeout: 20000 });
    out[scene] = await page.evaluate(async (scene) => {
      const kit = screensaverScene.now, at = [];
      kit.once(0); // the camera is where the companion is from the first picture
      const fires = (scene === 'night' ? kit.place.lamps({ cam: kit.cam }) : []).filter((one) => one.reach === 480).map((one) => one.x + kit.cam.x);
      const first = Math.min(9999, ...fires.map((x) => Math.abs(x - kit.guest.x)));
      for (let i = 0; i < 600; i += 1) { kit.once(0.1); at.push((kit.guest.x - kit.cam.x) / kit.size[0]); }
      const time = document.querySelector('body > .screensaver .screensaver-time');
      const { left } = time.getBoundingClientRect();
      const moon = Math.max(...Array.from({ length: 48 }, (_, i) => { const hour = kit.world.hour; kit.world.step(kit.world.time + i * 30, 30, kit.size, 560); return kit.world.moon.up > 0 && hour ? (kit.world.moon.x + 36) * kit.unit : 0; }));
      return { first, moon: Math.round(moon), left: Math.round(left), from: +Math.min(...at).toFixed(2), to: +Math.max(...at).toFixed(2), ink: time.dataset.ink, shade: Number(time.querySelector('.screensaver-shade').style.opacity) };
    }, scene);
    await page.keyboard.press('k'); await wait(page, 200);
  }
  //: One line, and whether it goes through the time that stands over it.
  await start(page, { scene: 'line' }); await wait(page, 1500);
  out.crossed = await page.evaluate(() => {
    const canvas = document.querySelector('body > .screensaver canvas.screensaver-back'), box = document.querySelector('body > .screensaver .screensaver-saver').getBoundingClientRect(), k = canvas.width / innerWidth;
    const px = (x, y, w, h) => canvas.getContext('2d').getImageData(Math.round(x * k), Math.round(y * k), Math.round(w * k), Math.round(h * k)).data.filter((v, i) => i % 4 === 0 && v > 60).length;
    return [px(box.left, box.top, box.width, box.height), px(0, 0, innerWidth, innerHeight) > 50];
  });
  await browser.close();
}

//: What somebody who had not built it found: a cut figure, a cut drawing, Back, and a start that shows another scene.
async function found(out) {
  const { browser, page } = await boot({ viewport: { width: 1440, height: 900 }, serviceWorkers: 'block' });
  const companion = (who) => page.evaluate((is) => { prefs.set('avatar-buddy', is); syncNameMarkBuddy(); }, who);
  await companion('off');
  await page.evaluate(() => screensaverDo('reset').then(() => screensaverDo('fetch', 'home')));
  const clips = () => page.evaluate(async () => {
    //: The app's opening curtain still up (just unlocked): the way in to the perch waits for it to rise.
    document.documentElement.classList.add('shell-curtain');
    await screensaverDo('start', 'home');
    const seen = new Set();
    //: Four seconds, and three from when the figure is there: a busy machine brought it in later than the four (30 s at most).
    for (let now = performance.now(), from = now, first = 0; now - from < 30000 && (now - from < 4000 || !first || now - first < 3000); now = performance.now()) {
      await new Promise(requestAnimationFrame);
      const buddy = document.querySelector('.screensaver #nm-buddy');
      if (buddy && !first) first = now;
      if (buddy) document.documentElement.classList.remove('shell-curtain');
      if (buddy) seen.add(`${getComputedStyle(buddy).clipPath} ${getComputedStyle(buddy).opacity}`);
    }
    return [...seen];
  });
  //: Brought in for the scene; then the person's own, still on its way in to its perch.
  out.clips = [await clips()];
  await page.keyboard.press('k'); await wait(page, 600);
  await companion('atlas');
  out.clips.push(await clips());
  await page.keyboard.press('k'); await wait(page, 4000);
  out.home = await page.evaluate(() => [nmb.away, document.getElementById('nm-buddy').classList.contains('nmb-away'), Boolean(document.getElementById('nm-buddy').closest('.screensaver'))]);
  await companion('off');
  //: Back ends it and moves nothing under it; the next Back is an ordinary one, and the next key is the person's.
  for (const tab of ['library', 'notes']) { await page.click(`#tab-bar button[data-tab="${tab}"]`); await wait(page, 1200); }
  const at = async () => [await page.evaluate(() => location.hash), await up(page)];
  await page.evaluate(() => screensaverDo('start', 'clock')); await wait(page, 500);
  out.back = [await at()];
  for (let i = 0; i < 2; i += 1) { await page.goBack().catch(() => 0); await wait(page, 1300); out.back.push(await at()); }
  //: What a start shows is said when it is not the scene chosen above.
  await page.evaluate(() => { navigator.getBattery = async () => ({ charging: !window.unplugged }); });
  await page.evaluate(() => screensaverDo('settings')); await page.waitForSelector('#screensaver-preview .screensaver');
  const says = (patch, unplugged = false) => page.evaluate(async ([p, off]) => { window.unplugged = off; await screensaverDo('set', p); document.dispatchEvent(new CustomEvent('screensaver-changed')); await new Promise((go) => setTimeout(go, 500)); return document.getElementById('screensaver-says').textContent; }, [patch, unplugged]);
  out.says = [await says({}), await says({ shuffle: true, mix: 'lake night' }), await says({ saver: true, saverScene: 'line' }, true)];
  await page.evaluate(() => screensaverDo('reset'));
  //: How much of each picture's side edges is painted, over a few starts: a shape that runs out of its picture is cut there.
  out.edges = await page.evaluate(async (named) => {
    const cut = {};
    //: A home has some of its rooms at each start, so it is started until every picture named has been in one.
    for (const [id, names] of Object.entries(named)) for (let go = 0; go < 12 && !names.every((name) => `${id} ${name}` in cut); go += 1) {
      await screensaverDo('fetch', id);
      const layer = Object.assign(document.createElement('div'), { className: 'screensaver' });
      document.body.append(layer);
      const scene = screensaverScene(layer, { ...(await screensaverDo('read')), scene: id });
      await scene.ready;
      for (const [name, w, h, draw] of scene.kit.place.paint()) for (let seed = 0; names.includes(name) && seed < 4; seed += 1) {
        const canvas = Object.assign(document.createElement('canvas'), { width: w, height: h });
        const ctx = canvas.getContext('2d', { willReadFrequently: true });
        ctx.save(); draw(ctx, screensaverPaint.dice(seed * 77 + 3), w, h); ctx.restore();
        const part = (x) => ctx.getImageData(x, 0, 1, h).data.filter((v, i) => i % 4 === 3 && v > 60).length / h;
        cut[`${id} ${name}`] = Math.max(cut[`${id} ${name}`] || 0, name === 'bough' ? 0 : part(0), part(w - 1));
      }
      scene.stop(); layer.remove();
    }
    return cut;
  }, { home: ['plant', 'young', 'leafy', 'fore'], night: ['oak', 'owl', 'birches', 'fox0'], lake: ['oak0', 'birches0', 'ferns0', 'reeds0', 'deer'], deep: ['coral0', 'ruin', 'wreck'], dusk: ['apple0', 'sheep0', 'bales'], meadow: ['oak0', 'pines0'], paper: ['castle', 'fir0'], pen: ['bough'] });
  await browser.close();
}

(async () => {
  const out = {};
  const third = (n) => (into) => read(into, n);
  await { presses, record, waits, quiet, read1: third(0), read2: third(1), read3: third(2), seen, settings, doors, chat, rest, phone, found }[process.env.PART](out);
  console.log(JSON.stringify(out));
})().catch((error) => { console.error(error); process.exit(1); });
