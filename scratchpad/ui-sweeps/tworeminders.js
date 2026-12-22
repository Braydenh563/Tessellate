// Two reminders in one line (review 2026-12-22, finding 14): named once, saved together, undone
// together, from the reminders box, the form and a selection. W=390 H=844 THEME=dark BASE=... node tworeminders.js
const { boot } = require('./lib.js');
const WORDS = 'call Sam tomorrow at 9am and email Jo on Friday at 3pm';
(async () => {
  const W = Number(process.env.W) || 1440, H = Number(process.env.H) || 900;
  const { page, browser } = await boot({ viewport: { width: W, height: H }, locale: 'en-GB', ...(W < 500 ? { isMobile: true, hasTouch: true } : {}) });
  const findings = [];
  const check = (ok, what) => { if (!ok) findings.push(what); };
  page.on('pageerror', (e) => findings.push('pageerror ' + String(e).slice(0, 140)));
  const count = () => page.evaluate(async () => { const all = await apiJson('/reminders'); return (all.items || all).length; });
  const until = async (n) => { for (let i = 0; i < 40 && (await count()) !== n; i++) await page.waitForTimeout(150); return count(); };
  //: The question's box, its colour against the page behind it, and what overflows.
  const line = (near) => page.evaluate((id) => {
    const ask = [...document.querySelectorAll('.qa-ask, .qa-row *')].find((el) => el.offsetParent && /two reminders/.test(el.textContent) && !el.children.length);
    if (!ask) return null;
    const rgb = (c) => { const x = document.createElement('canvas').getContext('2d'); x.fillStyle = c; x.fillRect(0, 0, 1, 1); return [...x.getImageData(0, 0, 1, 1).data]; };
    const lum = ([r, g, b]) => [r, g, b].map((v) => (v /= 255) <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4).reduce((s, v, i) => s + v * [0.2126, 0.7152, 0.0722][i], 0);
    let bg = ask; while (bg && rgb(getComputedStyle(bg).backgroundColor)[3] < 250) bg = bg.parentElement;
    const [a, b] = [lum(rgb(getComputedStyle(ask).color)), lum(bg ? rgb(getComputedStyle(bg).backgroundColor) : rgb(getComputedStyle(document.body).backgroundColor))];
    const r = ask.getBoundingClientRect(), box = document.getElementById(id).getBoundingClientRect();
    return { text: ask.textContent, x: Math.round(r.left), w: Math.round(r.width), h: Math.round(r.height), right: Math.round(r.right), gap: Math.round(r.top - box.bottom), font: getComputedStyle(ask).fontSize, contrast: Math.round((Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05) * 10) / 10, page: document.documentElement.scrollWidth };
  }, near);
  await page.evaluate(() => switchTab('reminders')); await page.waitForTimeout(1200);
  const start = await count();

  //: Below 1100 the form is a sheet behind New reminder.
  page.setDefaultTimeout(8000);
  const openForm = async () => { if (!(await page.locator('#reminder-magic').isVisible())) { await page.click('#reminders-new'); await page.waitForTimeout(600); } };
  await openForm();
  await page.fill('#reminder-magic', WORDS); await page.waitForTimeout(700);
  await page.press('#reminder-magic', 'Enter'); await page.waitForTimeout(900);
  const asked = await line('reminder-magic');
  console.log('magic', JSON.stringify(asked));
  check(asked && /Call Sam/.test(asked.text) && /Email Jo/.test(asked.text), 'the box did not name both');
  check(asked && asked.right <= W && asked.page <= W, 'the question runs off the page');
  check(asked && asked.contrast >= 4.5, 'the question is below 4.5:1');
  check((await count()) === start, 'saved before it was agreed');
  await page.press('#reminder-magic', 'Enter');
  check((await until(start + 2)) === start + 2, 'the second Add did not make two');
  const status = await page.evaluate(() => { const s = document.getElementById('reminder-magic-status'); const r = s.getBoundingClientRect(); return { text: s.textContent, right: Math.round(r.right), h: Math.round(r.height) }; });
  console.log('status', JSON.stringify(status));
  check(/Call Sam.*Email Jo/.test(status.text), 'the status names one: ' + status.text);
  await page.evaluate(() => performUndo());
  const left = await until(start);
  check(left === start, 'one undo left ' + (left - start));

  // The form.
  await openForm();
  await page.evaluate(() => revealReminderMore());
  {
    await page.fill('#reminder-text', WORDS); await page.waitForTimeout(700);
    await page.evaluate(() => { document.getElementById('reminder-priority').value = 'high'; });
    await page.evaluate(() => reminderComposeAdd()); await page.waitForTimeout(600);
    const form = await line('reminder-text');
    console.log('form', JSON.stringify(form));
    check(form && form.right <= W, 'the form did not name both');
    check((await count()) === start, 'the form saved before it was agreed');
    await page.evaluate(() => reminderComposeAdd());
    check((await until(start + 2)) === start + 2, 'the form did not make two');
    check((await page.inputValue('#reminder-text')) === '', 'the form kept its words');
    await page.waitForTimeout(500);
    const high = await page.evaluate(async () => { const all = await apiJson('/reminders'); return (all.items || all).filter((r) => r.priority === 'high').length; });
    check(high >= 2 && high % 2 === 0, 'the form lost its priority: ' + high);
  }

  // A field that saves one thing (a task box) asks for one at a time, however often Add is pressed.
  const single = await page.evaluate(async (words) => {
    const box = document.createElement('input'); document.body.append(box); box.value = words;
    quickAddAttach(box, 'reminder', { after: box }); await quickAddSlots(box);
    const said = [quickAddAsk(box), quickAddAsk(box)]; const text = box.nextElementSibling?.textContent || ''; box.nextElementSibling?.remove(); box.remove();
    return { said, text: text.slice(-28) };
  }, WORDS);
  check(single.said.every(Boolean) && /one at a time/.test(single.text), 'a one-thing field let two through: ' + JSON.stringify(single));

  // A selection.
  const before = await count();
  const sel = await page.evaluate((words) => { const f = window.remindFromSelection; return f ? Promise.resolve(f(words, null)).then(() => 'ran') : 'no function'; }, WORDS);
  await until(before + 2);
  const toastText = await page.evaluate(() => [...document.querySelectorAll('.toast')].map((t) => t.textContent).join(' | '));
  console.log('selection', sel, toastText.slice(0, 220));
  if (sel === 'ran') check((await count()) === before + 2, 'the selection did not make two');
  console.log(findings.length ? 'FINDINGS ' + JSON.stringify(findings, null, 1) : `ok ${W} ${process.env.THEME || 'light'}`);
  await browser.close();
  process.exit(findings.length ? 1 : 0);
})();
