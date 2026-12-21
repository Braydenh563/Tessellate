// The measure behind tests/test_slash_steps_1110.py: choose /list in the chat box and walk its stepped guide (kinds as
// ticks, a period, a word), reading the command line after each step, Back, Cancel and the panel's place against Send.
// Prints one JSON object. Env: BASE (the server), SWEEPS (scratchpad/ui-sweeps), W (viewport width, default 1440).
const { boot } = require(process.env.SWEEPS + '/lib.js');
(async () => {
  const W = Number(process.env.W || 1440);
  const { browser, page } = await boot({ viewport: { width: W, height: 900 }, serviceWorkers: 'block' });
  await page.evaluate(() => { location.hash = '#/chat'; }); await page.waitForSelector('#chat-input', { state: 'visible' });
  const panel = () => page.evaluate(() => {
    const s = document.querySelector('.slash-steps');
    if (!s) return null;
    const r = (e) => { const b = e.getBoundingClientRect(); return { top: b.top, bottom: b.bottom, left: b.left, right: b.right }; };
    const chips = [...s.querySelectorAll('.slash-args-chip')];
    return {
      ask: s.querySelector('.slash-steps-ask').textContent, chips: chips.map((c) => c.dataset.value),
      pressed: chips.filter((c) => c.getAttribute('aria-pressed') === 'true').map((c) => c.dataset.value),
      next: s.querySelector('.slash-steps-next').textContent, nextOff: s.querySelector('.slash-steps-next').disabled,
      backOff: s.querySelector('.slash-steps-back').disabled, word: Boolean(s.querySelector('.slash-steps-word')),
      input: document.getElementById('chat-input').value, box: r(s), send: r(document.getElementById('chat-send')),
      overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
    };
  });
  const choose = async () => {
    await page.fill('#chat-input', ''); await page.focus('#chat-input'); await page.keyboard.type('/list');
    await page.waitForFunction(() => [...document.querySelectorAll('#editor-menu-list [role=option]')].some((e) => e.textContent.includes('/list')), null, { timeout: 15000 });
    const at = await page.evaluate(() => [...document.querySelectorAll('#editor-menu-list [role=option]')].findIndex((e) => e.textContent.includes('/list')));
    for (let i = 0; i < at; i += 1) await page.keyboard.press('ArrowDown');
    await page.keyboard.press('Enter');
    await page.waitForSelector('.slash-steps', { timeout: 15000 });
  };
  const out = {};
  await choose();
  out.first = await panel();
  await page.click('.slash-args-chip[data-value="notes"]'); await page.click('.slash-args-chip[data-value="mind maps"]');
  out.ticked = await panel();
  await page.click('.slash-args-chip[data-value="notes"]');
  out.unticked = await panel();
  await page.click('.slash-args-chip[data-value="notes"]');
  await page.click('.slash-steps-next'); await page.waitForTimeout(100);
  out.period = await panel();
  await page.click('.slash-args-chip[data-value="last week"]');
  out.periodPicked = await panel();
  await page.click('.slash-steps-next'); await page.waitForTimeout(100);
  await page.fill('.slash-steps-word', 'night guard');
  out.word = await panel();
  await page.click('.slash-steps-back'); await page.waitForTimeout(100);
  out.back = await panel();
  await page.click('.slash-steps-next'); await page.waitForTimeout(100);
  await page.click('.slash-steps-next'); await page.waitForTimeout(100);
  out.done = await panel();
  out.doneInput = await page.inputValue('#chat-input');
  out.doneFocus = await page.evaluate(() => document.activeElement?.id);
  await choose();
  await page.click('.slash-args-chip[data-value="boards"]');
  await page.click('.slash-steps-cancel'); await page.waitForTimeout(100);
  out.cancelled = await panel();
  out.cancelInput = await page.inputValue('#chat-input');
  await browser.close();
  console.log(JSON.stringify(out));
})().catch((e) => { console.error(e); process.exit(1); });
