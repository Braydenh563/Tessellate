// Floating-panel head recipe (L-ui-modernisation-471, INBOX 1910): in every panel head the end group reads
// reset, help, minimise, close left to right, contiguous, equal gaps, Close at the same inset.
// BASE=http://127.0.0.1:8791 THEME=dark W=1440 node scratchpad/ui-sweeps/panel-headers.js
const { boot } = require('./lib.js');
(async () => {
  const { browser, page } = await boot({ viewport: { width: +(process.env.W || 1440), height: 900 } });
  const only = (process.env.OPENERS || '').split(',').filter(Boolean);
  const names = only.length ? only : await page.evaluate(() => Object.keys(window).filter((k) => /^open[A-Z]/.test(k) && typeof window[k] === 'function' && window[k].length === 0));
  const rows = [];
  for (const n of names) {
    await page.keyboard.press('Escape').catch(() => {});
    await page.evaluate(() => { for (const b of document.querySelectorAll('.sheet-close, .dialog-close, [data-close], .panel-min')) { if (b.getBoundingClientRect().width && !b.classList.contains('panel-min')) b.click(); } }).catch(() => {});
    await page.waitForTimeout(150);
    await page.evaluate(async (n) => { try { await Promise.race([window[n](), new Promise((r) => setTimeout(r, 1500))]); } catch (e) {} }, n);
    await page.waitForTimeout(600);
    // The panel is adopted a beat after it opens (panelMovable is a lazy module): wait for its reset button.
    await page.waitForSelector('.dialog-head .panel-reset', { state: 'attached', timeout: 2500 }).catch(() => {});
    await page.waitForTimeout(200);
    const m = await page.evaluate((n) => {
      const kind = (b) => b.classList.contains('panel-push') ? 'push' : b.classList.contains('panel-reset') ? 'reset' : b.classList.contains('panel-min') ? 'min'
        : (b.hasAttribute('data-help-for') || b.matches('[data-help-for] button, .help-btn, .help-toggle')) ? 'help'
        : /^close/i.test(b.getAttribute('aria-label') || b.title || '') || b.hasAttribute('data-close') || b.hasAttribute('data-close-dialog') ? 'close' : 'other';
      // A moved panel shows its reset; at the default place it is hidden, so show it to measure the group.
      for (const r of document.querySelectorAll('.panel-reset[hidden]')) r.hidden = false;
      const out = [];
      for (const head of document.querySelectorAll('.dialog-head')) {
        const hr = head.getBoundingClientRect(); if (!hr.width || hr.bottom < 0) continue;
        const btns = [...head.querySelectorAll('button, [data-help-for]')].filter((b) => b.getBoundingClientRect().width && getComputedStyle(b).visibility !== 'hidden');
        const seen = new Set(); const list = [];
        for (const b of btns) { if (seen.has(b) || (b.parentElement.closest('[data-help-for]') && b.parentElement.closest('[data-help-for]') !== b && btns.includes(b.parentElement.closest('[data-help-for]')))) continue; seen.add(b); list.push(b); }
        list.sort((a, b) => a.getBoundingClientRect().left - b.getBoundingClientRect().left);
        const k = list.map(kind); const oth = list.filter((b) => kind(b) === 'other').map((b) => (b.id || b.className || b.getAttribute('aria-label') || '').toString().slice(0, 28));
        if (!k.includes('reset') && !k.includes('help')) continue;
        if (!k.includes('close')) continue;
        const rs = list.map((b) => b.getBoundingClientRect());
        const hs = getComputedStyle(head);
        const last = rs[rs.length - 1];
        const cardEl = head.closest('dialog, .card, [role=dialog]') || head.parentElement;
        out.push({ opener: n, panel: cardEl.id || head.parentElement.id || (cardEl.className || '').toString().slice(0, 30), order: k.join(' '), other: oth.join('|'),
          closeInset: Math.round((hr.right - last.right) * 10) / 10, headPadR: parseFloat(hs.paddingRight),
          cardInset: Math.round((cardEl.getBoundingClientRect().right - last.right) * 10) / 10,
          gaps: rs.slice(1).map((r, i) => Math.round((r.left - rs[i].right) * 10) / 10).join(',') });
      }
      return out;
    }, n);
    rows.push(...m);
  }
  const uniq = [...new Map(rows.map((r) => [r.panel + r.order + r.closeInset, r])).values()];
  const want = /^(?:other )*(?:reset )?(?:help )?(?:min )?close$/;
  for (const r of uniq) console.log((want.test(r.order) ? 'ok  ' : 'BAD ') + JSON.stringify(r));
  await browser.close();
})();
