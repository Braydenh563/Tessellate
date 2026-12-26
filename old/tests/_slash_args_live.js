// The measure behind tests/test_slash_args_854.py: choose a "/" command in the chat box and read the argument helper
// (chips, the live line, its place against the Send button, the keyboard and Escape). Prints one JSON object.
// Env: BASE (the server), SWEEPS (scratchpad/ui-sweeps), W (viewport width, default 1440).
const { boot } = require(process.env.SWEEPS + '/lib.js');
(async () => {
  const W = Number(process.env.W || 1440);
  const { browser, page } = await boot({ viewport: { width: W, height: 900 }, serviceWorkers: 'block' });
  await page.evaluate(() => { location.hash = '#/chat'; }); await page.waitForSelector('#chat-input', { state: 'visible' });
  await page.evaluate(async () => {
    await api('/entries', { method: 'POST', body: JSON.stringify({ content: 'Golf after work', category: 'Sport', tags: ['golf'] }) });
  });
  const strip = () => page.evaluate(() => {
    const s = document.querySelector('.slash-args');
    if (!s) return null;
    const r = (e) => { const b = e.getBoundingClientRect(); return { top: b.top, bottom: b.bottom, left: b.left, right: b.right, w: b.width, h: b.height }; };
    const chips = [...s.querySelectorAll('button')];
    return {
      chips: chips.map((c) => c.dataset.value), hints: chips.map((c) => c.textContent),
      line: s.querySelector('.slash-args-line').textContent, box: r(s), send: r(document.getElementById('chat-send')),
      input: document.getElementById('chat-input').value, pressed: chips.filter((c) => c.getAttribute('aria-pressed') === 'true').map((c) => c.dataset.value),
      chipH: Math.min(...chips.map((c) => c.getBoundingClientRect().height)), overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
    };
  });
  const type = async (text) => { await page.fill('#chat-input', ''); await page.focus('#chat-input'); await page.keyboard.type(text); await page.waitForTimeout(400); };
  const out = {};
  //: Types the command, waits for its row in the "/" menu (the list is fetched on the first "/"), walks to it and presses Enter.
  const choose = async (name, expectStrip = true) => {
    await page.fill('#chat-input', ''); await page.focus('#chat-input'); await page.keyboard.type(`/${name}`);
    await page.waitForFunction((n) => [...document.querySelectorAll('#editor-menu-list [role=option]')].some((e) => e.textContent.includes(`/${n} `) || e.textContent.includes(`/${n}`)), name, { timeout: 15000 });
    const at = await page.evaluate((n) => [...document.querySelectorAll('#editor-menu-list [role=option]')].findIndex((e) => e.textContent.includes(`/${n}`)), name);
    for (let i = 0; i < at; i += 1) await page.keyboard.press('ArrowDown');
    await page.keyboard.press('Enter');
    if (expectStrip) await page.waitForSelector('.slash-args', { timeout: 15000 }); else await page.waitForTimeout(800);
  };
  await choose('made');
  out.made = await strip();
  await page.click('.slash-args-chip[data-value="yesterday"]'); await page.waitForTimeout(100);
  out.madeYesterday = await strip();
  await page.keyboard.type(' x'); out.typedOn = (await strip())?.line;
  await page.fill('#chat-input', '/made '); await page.keyboard.press('End');
  await page.focus('#chat-input'); await page.keyboard.press('ArrowUp');
  out.focusOnChip = await page.evaluate(() => document.activeElement?.className || '');
  await page.keyboard.press('ArrowRight'); await page.keyboard.press('Enter'); await page.waitForTimeout(100);
  out.keyboardPick = (await strip())?.input;
  await page.keyboard.press('Escape'); await page.waitForTimeout(100);
  out.afterEscape = await strip();
  out.focusAfterEscape = await page.evaluate(() => document.activeElement?.id);
  await choose('recent');
  out.recent = await strip();
  await page.fill('#chat-input', ''); await page.waitForTimeout(100);
  out.clearedBox = await strip();
  await choose('count');
  out.count = await strip();
  await choose('find', false);
  out.find = await strip();
  await choose('due');
  out.due = await strip();
  await browser.close();
  console.log(JSON.stringify(out));
})().catch((e) => { console.error(e); process.exit(1); });
