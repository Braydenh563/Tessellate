// Driver for tests/test_chat_dock_live.py: the Thinking fold's chevron and the model picker's height, measured in a browser.
const { boot } = require(process.env.SWEEPS + '/lib.js');
const NAMES = ['hf.co/unsloth/Qwen3-GGUF:Q4', 'hf.co/bartowski/Llama-GGUF:Q4', 'hf.co/x/Gemma-GGUF:Q4',
  'gemma3:4b', 'llama3.2:3b', 'qwen3:8b', 'mistral:7b', 'phi4:14b', 'smollm2:1.7b',
  // Enough that a 600px window cannot hold them all: nine fit the menu's 528px once its rows tightened (w-uipass-chat).
  ...Array.from({ length: 15 }, (_, i) => `local-model-${i + 1}:7b`)];
(async () => {
  const out = { chevron: null, menus: {} };
  for (const height of [600, 768, 1080]) {
    const { page, browser } = await boot({ viewport: { width: 1440, height } });
    await page.waitForTimeout(1000);
    if (height === 768) {
      out.chevron = await page.evaluate(async () => {
        const host = document.createElement('div');
        host.className = 'msg assistant';
        host.style.cssText = 'position:fixed;top:100px;left:300px;width:600px;z-index:9999';
        const steps = document.createElement('div');
        steps.className = 'agent-steps';
        host.appendChild(steps);
        const fold = thinkingFold(false);
        thinkingPaint(fold, 'some reasoning\n\nmore lines');
        steps.appendChild(fold);
        document.body.appendChild(host);
        await document.fonts.ready;
        await new Promise((r) => setTimeout(r, 600)); // the bubble's entrance animation, not the fold, moves it first
        const read = () => {
          const r = fold.querySelector('summary').getBoundingClientRect();
          const a = getComputedStyle(fold.querySelector('summary'), '::after');
          // The chevron is the summary's last flex item, `a.width` wide and flush with its inline-end padding.
          const pad = parseFloat(getComputedStyle(fold.querySelector('summary')).paddingRight);
          return { x: r.right - pad - parseFloat(a.width) / 2, y: r.top + r.height / 2, w: parseFloat(a.width), h: parseFloat(a.height) };
        };
        const closed = read();
        fold.open = true;
        await new Promise((r) => setTimeout(r, 400));
        return { closed, open: read() };
      });
    }
    await page.evaluate(() => switchTab('chat'));
    await page.waitForTimeout(1200);
    await page.evaluate((names) => {
      const s = document.getElementById('chat-feature-model');
      s.innerHTML = '<option value="">Inherited: gemma3:4b</option>' + names.map((n) => `<option value="${n}">${n}</option>`).join('');
    }, NAMES);
    await page.waitForTimeout(500);
    await page.locator('#chat-dock-more-btn').click();
    await page.locator('#chat-feature-model ~ button.select-opener').click();
    await page.waitForTimeout(800);
    out.menus[height] = await page.evaluate(() => {
      const open = () => [...document.querySelectorAll('.select-menu.model-menu')].find((m) => !m.classList.contains('hidden'));
      const box = (m) => { const r = m.getBoundingClientRect(); return { top: r.top, bottom: r.bottom, left: r.left, right: r.right }; };
      const before = box(open());
      const menu = open();
      for (const head of menu.querySelectorAll('.mm-group-head')) if (head.getAttribute('aria-expanded') !== 'true') head.click();
      const m = open();
      m.scrollTop = m.scrollHeight;
      const mr = m.getBoundingClientRect();
      const last = [...m.querySelectorAll('.mm-option')].filter((o) => o.offsetParent).pop().getBoundingClientRect();
      return { before, after: box(m), vw: innerWidth, vh: innerHeight, lastInMenu: last.top >= mr.top - 1 && last.bottom <= mr.bottom + 1,
        searchOffset: m.querySelector('.mm-search').getBoundingClientRect().top - mr.top, scrollable: m.scrollHeight > m.clientHeight };
    });
    await browser.close();
  }
  console.log(JSON.stringify(out));
})();
