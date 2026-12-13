// itemcards.js: a chat answer with item cards (composer_items, reply-items.js) at 1440 and 390.
// Seeds two notes, asks "show me my tables" and "the checklist in Trip to Lisbon", then measures
// every card's box against its answer bubble and the window: no card overflows, no page scroll sideways.
//   BASE=http://127.0.0.1:8791 node scratchpad/ui-sweeps/itemcards.js
const { boot } = require('./lib');

const BUDGET = '# Budget 2026\n\nSpending by month:\n\n| Month | Rent | Food | Transport | Utilities | Notes about the month |\n| --- | ---: | --- | --- | --- | --- |\n| January | 1200 | 340 | 90 | 120 | a long note that would widen the table past a phone |\n| February | 1200 | 310 | 85 | 118 | quiet |\n| March | 1250 | 365 | 80 | 110 | moved flat |\n| April | 1250 | 290 | 70 | 100 | |\n\n## Second table\n\n| Item | Cost |\n|---|---|\n| Bike | 400 |';
const TRIP = '# Trip to Lisbon\n\n- [ ] Book hotel\n- [x] Flights\n- [ ] Tram pass\n\n```mermaid\nflowchart LR\n  A[Airport] --> B[Hotel]\n```';

async function ask(page, question) {
  const before = await page.evaluate(() => document.querySelectorAll('.reply-items-panel').length);
  await page.fill('#chat-input', question);
  await page.keyboard.press('Enter');
  await page.waitForFunction((n) => document.querySelectorAll('.reply-items-panel').length > n, before, { timeout: 30000 });
  await page.waitForTimeout(400);
}

async function measure(page, width) {
  return page.evaluate((width) => {
    const out = { width, pageScrollX: document.documentElement.scrollWidth - document.documentElement.clientWidth, panels: [] };
    for (const panel of document.querySelectorAll('.reply-items-panel')) {
      const host = panel.closest('.msg, .chat-msg, [data-role]') || panel.parentElement;
      const hb = host.getBoundingClientRect();
      const pb = panel.getBoundingClientRect();
      const cards = [...panel.querySelectorAll('.reply-item')].map((c) => {
        const b = c.getBoundingClientRect();
        return { kind: c.className.replace('reply-item reply-item-', ''), x: Math.round(b.left), w: Math.round(b.width), h: Math.round(b.height),
          overRight: Math.round(b.right - pb.right), scrollOver: c.scrollWidth - c.clientWidth };
      });
      const grid = getComputedStyle(panel.querySelector('.reply-items')).gridTemplateColumns;
      out.panels.push({ panelW: Math.round(pb.width), hostRight: Math.round(hb.right), panelRight: Math.round(pb.right), viewport: innerWidth, columns: grid.split(' ').length, cards });
    }
    return out;
  }, width);
}

(async () => {
  let bad = 0;
  for (const viewport of [{ width: 1440, height: 900 }, { width: 390, height: 844 }]) {
    const { browser, page } = await boot({ viewport });
    if (viewport.width === 1440) {
      await page.evaluate(async ([a, b]) => { for (const content of [a, b]) await apiJson('/entries', { method: 'POST', body: JSON.stringify({ content }) }); }, [BUDGET, TRIP]);
    }
    await page.evaluate(() => switchTab('chat'));
    await page.waitForTimeout(600);
    await ask(page, 'show me my tables');
    await ask(page, 'the checklist in Trip to Lisbon');
    const m = await measure(page, viewport.width);
    console.log(JSON.stringify(m));
    if (m.pageScrollX > 0) { bad++; console.log(`FIND page scrolls sideways by ${m.pageScrollX} at ${viewport.width}`); }
    for (const p of m.panels) {
      if (p.panelRight > p.viewport) { bad++; console.log(`FIND panel past the window at ${viewport.width}: ${p.panelRight} > ${p.viewport}`); }
      for (const c of p.cards) if (c.overRight > 0 || c.scrollOver > 0) { bad++; console.log(`FIND card overflows at ${viewport.width}: ${JSON.stringify(c)}`); }
    }
    await browser.close();
  }
  console.log(bad ? `${bad} finding(s)` : 'no findings');
})();
