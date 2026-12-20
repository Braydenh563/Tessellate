// Share-bar cards of a counted answer (L-chat-717): "most common categories", "top tags", "most common topics".
// Measures: cards present, bar fill (scaleX) against the count, each card a button that opens its category or tag,
// the records column non-empty, text contrast, both themes (THEME=dark) and widths (W=360).
//   BASE=http://127.0.0.1:8792 THEME=dark W=360 node scratchpad/ui-sweeps/statsbars717.js
const { boot } = require('./lib.js');
(async () => {
  const { browser, page } = await boot({ viewport: { width: Number(process.env.W || 1280), height: 900 } });
  await page.evaluate(async () => {
    const have = await apiJson('/entries').catch(() => []);
    if ((have.length || 0) >= 8) return;
    const rows = [['Courses & Study', ['physics'], 4], ['Hobbies', ['garden'], 2], ['Home', [], 1]];
    for (const [category, tags, n] of rows) for (let i = 0; i < n; i++) await apiJson('/entries', { method: 'POST', body: JSON.stringify({ content: `${category} note ${i + 1}: some words here.`, category, tags }) });
  });
  await page.evaluate(() => { switchTab('notes'); showNotesSection('ask'); });
  await page.waitForTimeout(800);
  const out = {};
  for (const q of (process.env.Q ? [process.env.Q] : ['most common categories', 'top tags', 'most common topics'])) {
    await page.evaluate((s) => askQuestion(s), q).catch(() => {});
    await page.waitForSelector('.reply-layout[data-layout="bars"] .reply-bars-card', { timeout: 20000 }).catch(() => {});
    await page.waitForTimeout(2500);
    out[q] = await page.evaluate(() => {
      const panels = [...document.querySelectorAll('.reply-layout[data-layout="bars"]')];
      const panel = panels[panels.length - 1];
      if (!panel) return { panel: false, answer: document.querySelector('#ai-answer')?.textContent?.slice(0, 120) };
      const cards = [...panel.querySelectorAll('.reply-bars-card')];
      const rgb = (c) => (c.match(/[\d.]+/g) || []).slice(0, 3).map(Number);
      const lum = ([r, g, b]) => { const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; }; return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b); };
      const ratio = (a, b) => { const [x, y] = [lum(rgb(a)), lum(rgb(b))].sort((p, q) => q - p); return +((x + 0.05) / (y + 0.05)).toFixed(2); };
      const fills = cards.map((c) => { const f = c.querySelector('.reply-meter-fill'); const t = f.parentElement.getBoundingClientRect().width; return { share: +f.dataset.share, drawn: +(f.getBoundingClientRect().width / t).toFixed(3), count: c.querySelector('.reply-bars-figure').textContent }; });
      const c0 = cards[0];
      const bg = getComputedStyle(c0).backgroundColor;
      return {
        lead: panel.querySelector('.reply-layout-lead')?.textContent, cards: cards.length, tags: [...new Set(cards.map((c) => c.tagName))], fills,
        groups: [...panel.querySelectorAll('.reply-layout-group')].map((h) => h.textContent),
        titleContrast: ratio(getComputedStyle(c0.querySelector('.embed-card-title')).color, bg),
        metaContrast: ratio(getComputedStyle(c0.querySelector('.embed-card-meta')).color, bg),
        fillOnTrack: ratio(getComputedStyle(c0.querySelector('.reply-meter-fill')).backgroundColor, getComputedStyle(c0.querySelector('.reply-meter')).backgroundColor),
        card0: (({ width, height }) => ({ width: Math.round(width), height: Math.round(height) }))(c0.getBoundingClientRect()),
        overflowX: document.documentElement.scrollWidth > innerWidth,
        records: document.querySelectorAll('#raw-results > li[data-id]').length,
        answerText: document.querySelector('#ai-answer')?.textContent?.slice(0, 100),
      };
    });
  }
  // Open the first card of the last answer: the Notes list filters to it.
  await page.evaluate(() => document.querySelector('.reply-layout[data-layout="bars"] .reply-bars-card').click());
  await page.waitForTimeout(1200);
  out.opened = await page.evaluate(() => ({ tab: prefs.get('activeTab', null), search: document.getElementById('note-search')?.value, category: typeof activeCategory === 'undefined' ? null : activeCategory }));
  console.log(JSON.stringify(out, null, 1));
  await browser.close();
})();
