// Driver for tests/test_reset_ask_live.py: every settings reset asks what to keep, measured in a browser.
const { boot } = require(process.env.SWEEPS + '/lib.js');
const wait = (page, ms) => page.waitForTimeout(ms);
const open = async (page, name) => { await page.evaluate((n) => openSettingsModal(n), name); await wait(page, 1500); };
//: Change a control the way a person does: its own events.
const change = (page, id, value) => page.evaluate(([id, value]) => {
  const el = document.getElementById(id);
  el.closest('details')?.setAttribute('open', '');
  if (el.type === 'checkbox') el.click();
  else { el.value = value ?? [...el.options].find((o) => o.value !== el.value).value; el.dispatchEvent(new Event('input', { bubbles: true })); el.dispatchEvent(new Event('change', { bubbles: true })); }
}, [id, value]);
const header = (page, name) => page.evaluate((n) => {
  const b = document.querySelector(`#settings-${n} .settings-reset-section`);
  return b && !b.hidden ? b.textContent : null;
}, name);
const press = async (page, selector) => { await page.click(selector); await wait(page, 700); };
const read = (page) => page.evaluate(async () => {
  const o = document.querySelector('.confirm-overlay');
  //: The card grows in: its place is read once it stands.
  await Promise.all((o?.getAnimations({ subtree: true }) || []).map((a) => a.finished.catch(() => {})));
  const toast = [...document.querySelectorAll('.toast')].pop()?.textContent || '';
  if (!o) return { dialog: null, toast };
  const card = o.querySelector('.confirm-card').getBoundingClientRect();
  return {
    toast,
    dialog: {
      title: o.querySelector('h3').textContent,
      rows: [...o.querySelectorAll('.reset-sections label')].map((l) => [l.querySelector('.reset-words').firstChild.textContent, l.querySelector('small')?.textContent || '']),
      heights: [...o.querySelectorAll('.reset-sections label')].map((l) => Math.round(l.getBoundingClientRect().height)),
      focus: document.activeElement?.type === 'checkbox' && o.contains(document.activeElement),
      card: { left: card.left, right: card.right, top: card.top, bottom: card.bottom },
      vw: innerWidth, vh: innerHeight,
    },
  };
});
const focused = (page) => page.evaluate(() => document.activeElement?.className || document.activeElement?.id || '');
const value = (page, id) => page.evaluate((id) => { const el = document.getElementById(id); return el.type === 'checkbox' ? String(el.checked) : el.value; }, id);

(async () => {
  const out = {};
  const { page, browser } = await boot({ viewport: { width: 1440, height: 900 } });
  await wait(page, 1500);
  await open(page, 'general');
  const before = { week: await value(page, 'pref-week-start'), mute: await value(page, 'pref-notif-mute-except-reminders') };
  await change(page, 'pref-week-start'); await change(page, 'pref-notif-mute-except-reminders'); await wait(page, 1200);
  const changed = { week: await value(page, 'pref-week-start'), mute: await value(page, 'pref-notif-mute-except-reminders') };
  out.header = await header(page, 'general');
  await press(page, '#settings-general .settings-reset-section');
  out.general = await read(page);
  await page.keyboard.press('Escape'); await wait(page, 400);
  out.escaped = { open: !!(await read(page)).dialog, focus: await focused(page), week: await value(page, 'pref-week-start') === changed.week };
  await press(page, '#settings-general .settings-reset-section');
  //: Untick the first row, keep it.
  await page.click('.reset-sections label:nth-child(1) input');
  await press(page, '.confirm-overlay .confirm-actions button.danger'); await wait(page, 800);
  out.kept = { week: await value(page, 'pref-week-start'), mute: await value(page, 'pref-notif-mute-except-reminders'), before, changed };
  //: One change left: no question.
  out.one = { header: await header(page, 'general') };
  await press(page, '#settings-general .settings-reset-section');
  Object.assign(out.one, await read(page));

  await open(page, 'appearance');
  await page.evaluate(() => { prefs.set('accent', 'rose'); renderAppearance(); });
  await change(page, 'font-seg'); await change(page, 'glass-toggle'); await wait(page, 1200);
  out.appearanceHeader = await header(page, 'appearance');
  await press(page, '#settings-appearance .settings-reset-section');
  out.appearance = await read(page);
  await page.keyboard.press('Escape'); await wait(page, 300);
  await press(page, '#appearance-reset');
  out.link = await read(page);
  await page.keyboard.press('Escape'); await wait(page, 300);
  await change(page, 'bg-art-toggle'); await change(page, 'bg-motion'); await change(page, 'bg-intensity', '40'); await wait(page, 900);
  await page.evaluate(() => renderAppearance());
  await page.evaluate(() => document.getElementById('bg-reset').closest('details').setAttribute('open', ''));
  await press(page, '#bg-reset');
  out.background = await read(page);
  await page.keyboard.press('Escape'); await wait(page, 300);
  out.backgroundFocus = await focused(page);
  //: The screensaver's own button and the shortcuts' one, each with two changes.
  await page.evaluate(() => screensaverDo('set', { dim: 20, logo: false }));
  await page.evaluate(() => document.getElementById('screensaver-reset').closest('details').setAttribute('open', ''));
  await wait(page, 900);
  await press(page, '#screensaver-reset');
  out.screensaver = await read(page);
  await page.keyboard.press('Escape'); await wait(page, 300);
  await open(page, 'shortcuts');
  await page.evaluate(() => prefs.set('keyboardShortcuts', JSON.stringify(Object.fromEntries(Object.keys(DEFAULT_SHORTCUTS).slice(0, 2).map((id, i) => [id, `Alt+${i + 1}`])))));
  //: The page reads them as it starts.
  await page.evaluate(() => { shortcuts = loadShortcuts(); });
  await press(page, '#shortcuts-reset-settings');
  out.shortcuts = await read(page);
  await press(page, '.confirm-overlay .confirm-actions button.danger');
  out.shortcutsAfter = await page.evaluate(() => [prefs.get('keyboardShortcuts', null), [...document.querySelectorAll('.toast')].pop()?.textContent]);
  await open(page, 'appearance');
  await press(page, '#appearance-reset');
  await press(page, '.confirm-overlay .confirm-actions button.danger'); await wait(page, 1200);
  out.after = { header: await header(page, 'appearance'), accent: await page.evaluate(() => localStorage.getItem('accent')), focus: await focused(page) };
  //: Popped out, the sections are in the panel: the link there asks the same way.
  await open(page, 'appearance');
  await page.evaluate(() => openAppearancePanel());
  await wait(page, 1500);
  await change(page, 'font-seg'); await change(page, 'glass-toggle'); await wait(page, 900);
  await page.evaluate(() => document.getElementById('appearance-reset').click());
  await wait(page, 700);
  out.popped = await read(page);
  out.popped.onTop = await page.evaluate(() => {
    const go = document.querySelector('.confirm-overlay button.danger');
    const box = go?.getBoundingClientRect();
    return !!box && document.elementFromPoint(box.x + box.width / 2, box.y + box.height / 2) === go;
  });
  //: Out of the way: left open, it was what the next question's test read.
  await page.click('.confirm-overlay .confirm-actions button.danger'); await wait(page, 1200);
  //: "Clear my changes" under the theme gallery takes several at once, so it asks too.
  await open(page, 'appearance');
  await page.evaluate(() => {
    prefs.set('accent-custom', '#aa3355');
    prefs.set('page-bg', '#f4efe6');
    renderAppearance();
    document.getElementById('theme-clear-overrides').click();
  });
  await wait(page, 700);
  out.overrides = await read(page);
  await page.keyboard.press('Escape');
  await wait(page, 400);
  out.overridesKept = await page.evaluate(() => prefs.has('accent-custom') && prefs.has('page-bg'));
  //: Asked for by its own name, not as a reset of the theme, which it keeps; and it can be taken back.
  const undone = async (press) => {
    await page.evaluate(() => document.querySelectorAll('.toast').forEach((el) => el.remove()));
    await press();
    const gone = await page.evaluate(() => ['themePreset', 'accent-custom', 'page-bg'].filter((key) => !prefs.has(key)));
    await wait(page, 900);
    await page.evaluate(() => [...document.querySelectorAll('.toast button')].find((b) => b.textContent === 'Undo')?.click());
    await wait(page, 700);
    return { gone, back: await page.evaluate(() => [prefs.get('themePreset', ''), prefs.get('accent-custom', ''), prefs.get('page-bg', '')]) };
  };
  await page.evaluate(() => { applyThemePreset('default'); prefs.set('accent-custom', '#aa3355'); prefs.set('page-bg', '#f4efe6'); renderAppearance(); });
  out.cleared = await undone(async () => {
    await page.evaluate(() => document.getElementById('theme-clear-overrides').click()); await wait(page, 600);
    await page.click('.confirm-overlay .confirm-actions button.danger'); await wait(page, 300);
  });
  out.themeOnly = await undone(async () => { await page.evaluate(() => document.getElementById('theme-reset').click()); await wait(page, 300); });
  //: A radius stored at the look's own value is no change while the look is on, and was one once it had gone.
  await page.evaluate(() => { prefs.set('radius', themeValue('radius')); renderAppearance(); document.getElementById('appearance-reset').click(); });
  await wait(page, 700);
  out.wholeReset = { rows: (await read(page)).dialog?.rows };
  await page.click('.confirm-overlay .confirm-actions button.danger'); await wait(page, 1200);
  out.wholeReset.left = await page.evaluate(() => [prefs.has('radius'), resetAppearance.changes().filter((one) => one.count).map((one) => one.key)]);
  //: One setting with no question still has its Undo: the tab order.
  await open(page, 'general');
  out.tabs = await page.evaluate(async () => {
    const before = tabBarOrder.names();
    tabBarOrder.move(before[1], 1);
    await ensureModule('tabOrder').catch(() => {});
    tabBarOrder.reset();
    const undo = [...document.querySelectorAll('.toast button')].find((b) => b.textContent === 'Undo' && b.closest('.toast').textContent.includes('first order'));
    const reset = tabBarOrder.names().join();
    undo?.click();
    return { offered: !!undo, reset: reset === before.join(), back: tabBarOrder.names()[2] === before[1] };
  });
  await browser.close();

  const phone = await boot({ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true, colorScheme: 'dark' });
  await wait(phone.page, 1500);
  await phone.page.evaluate(() => { document.documentElement.dataset.theme = 'dark'; });
  await open(phone.page, 'general');
  await change(phone.page, 'pref-week-start'); await change(phone.page, 'pref-notif-mute-except-reminders'); await wait(phone.page, 1200);
  await phone.page.tap('#settings-general .settings-reset-section'); await wait(phone.page, 700);
  out.phone = await read(phone.page);
  await phone.browser.close();
  console.log(JSON.stringify(out));
})().catch((e) => { console.error(e); process.exit(1); });
