// L-chat-725: one order on every movable panel head: glyph, title, help, then one right-aligned group of
// reset, push, the head's own buttons (star, pin, more), minimise, Close. Opens every panel a bare opener
// can open, shows the reset and push a moved panel shows, and measures left edges. Prints FAIL lines; none
// means it holds. Before the fix: Find anything reset x 398 left of its title (right 566); New space reset
// x 644 between the title and the help. BASE=http://127.0.0.1:8790 node headorder725.js
const { boot } = require('./lib.js');
const OPENERS = (process.env.OPENERS || '').split(',').filter(Boolean);
(async () => {
  const { browser, page } = await boot({ viewport: { width: 1440, height: 900 } });
  const names = OPENERS.length ? OPENERS : await page.evaluate(() => Object.keys(window).filter((k) => /^open[A-Z]/.test(k) && typeof window[k] === 'function' && window[k].length === 0));
  const seen = new Set();
  let fails = 0;
  for (const name of names) {
    await page.keyboard.press('Escape').catch(() => {});
    await page.waitForTimeout(150);
    await page.evaluate(async (n) => { try { await Promise.race([window[n](), new Promise((r) => setTimeout(r, 1500))]); } catch (e) { /* an opener that needs an argument */ } }, name);
    await page.waitForTimeout(600);
    const heads = await page.evaluate(() => {
      const out = [];
      for (const head of document.querySelectorAll('.dialog-head')) {
        const reset = head.querySelector('.panel-reset');
        const push = head.querySelector('.panel-push');
        if (!reset || !push || !head.getBoundingClientRect().width) continue;
        reset.hidden = push.hidden = false;
        const left = (el) => el && el.getBoundingClientRect().width ? Math.round(el.getBoundingClientRect().left) : null;
        const title = head.querySelector('.dialog-head-title');
        const help = [...head.querySelectorAll('[data-help-for]')].find((el) => el.getBoundingClientRect().width);
        const close = head.querySelector('button[aria-label^="Close"], button[title^="Close"], button[data-close]');
        const group = [...head.querySelectorAll('button')].filter((b) => b.getBoundingClientRect().width && b.getBoundingClientRect().left >= reset.getBoundingClientRect().left);
        const gaps = group.slice(1).map((b, i) => Math.round(b.getBoundingClientRect().left - group[i].getBoundingClientRect().right));
        out.push({ name: (head.closest('[id]') || {}).id || title?.textContent.trim().slice(0, 30), titleRight: title ? Math.round(title.getBoundingClientRect().right) : 0,
          help: left(help), reset: left(reset), push: left(push), min: left(head.querySelector('.panel-min')), close: left(close), widestGap: Math.max(0, ...gaps),
          afterClose: close ? Math.round(head.getBoundingClientRect().right - close.getBoundingClientRect().right) : null });
        reset.hidden = push.hidden = true;
      }
      return out;
    });
    for (const h of heads) {
      if (seen.has(h.name)) continue;
      seen.add(h.name);
      const bad = [];
      if (h.reset <= h.titleRight) bad.push('reset is not right of the title');
      if (h.help !== null && h.help > h.reset && h.help < (h.close ?? Infinity) && h.help - h.titleRight < 40) bad.push('reset sits before the help');
      if (!(h.reset < h.push)) bad.push('push is not after reset');
      if (h.min !== null && !(h.push < h.min)) bad.push('minimise is not after push');
      if (h.close !== null && !((h.min ?? h.push) < h.close)) bad.push('Close is not last');
      if (h.widestGap > 16) bad.push(`the group is split by a ${h.widestGap} px gap`);
      console.log(`${bad.length ? 'FAIL' : 'ok'} ${name} ${JSON.stringify(h)}${bad.length ? ' ' + bad.join('; ') : ''}`);
      fails += bad.length ? 1 : 0;
    }
  }
  console.log(`${seen.size} heads measured, ${fails} out of order`);
  await browser.close();
})();
