// Driver for tests/test_target_size_lint_c559.py: every tab, the Web panel with results and the Ask tab at 1440 and 390, each visible control's hit box against the 24px floor (WCAG 2.2 2.5.8).
const { boot } = require(process.env.SWEEPS + '/lib.js');
const RESULTS = Array.from({ length: 4 }, (_, i) => ({ title: `Result ${i} about local-first software and its many ideals`, url: `https://example.org/p/${i}`, domain: 'example.org', snippet: 'A snippet long enough to wrap onto a second line in a narrow panel, for the spacing check.', via: ['duckduckgo'], engine: 'searxng' }));
// A control's hit box is what a press reaches: its own box, or the run of points through its centre that still land on it where a pseudo-element overhangs it.
function survey() {
  const sel = 'button, a[href], input:not([type=hidden]), select, textarea, [role=button], [role=separator], [role=tab], [role=slider], [role=menuitem], summary';
  const bad = [];
  for (const el of document.querySelectorAll(sel)) {
    const r = el.getBoundingClientRect();
    if (r.width <= 1 || r.height <= 1 || el.closest('.visually-hidden')) continue;
    // A closed <details> keeps its content's boxes but renders and hit-tests none of it (the reminder form under "More options"): not a visible control. Its summary is.
    const fold = el.closest('details:not([open])');
    if (fold && !(el.tagName === 'SUMMARY' && el.parentElement === fold)) continue;
    const cs = getComputedStyle(el);
    if (cs.visibility === 'hidden' || cs.pointerEvents === 'none' || el.disabled) continue;
    if (r.bottom < 0 || r.top > innerHeight || r.right < 0 || r.left > innerWidth) continue;
    const cx = r.left + r.width / 2, cy = r.top + r.height / 2;
    const reach = (dx, dy) => { const e = document.elementFromPoint(cx + dx, cy + dy); return !!e && (e === el || el.contains(e)); };
    const extent = (axis) => { let lo = 0, hi = 0; while (lo > -24 && reach(axis ? 0 : lo - 1, axis ? lo - 1 : 0)) lo -= 1; while (hi < 24 && reach(axis ? 0 : hi + 1, axis ? hi + 1 : 0)) hi += 1; return hi - lo + 1; };
    const w = Math.max(r.width, extent(0)), h = Math.max(r.height, extent(1));
    if (w < 24 || h < 24) bad.push(`${el.tagName.toLowerCase()}${el.id ? '#' + el.id : ''}${[...el.classList].slice(0, 2).map((c) => '.' + c).join('')} ${Math.round(r.width)}x${Math.round(r.height)}`);
  }
  // Two result titles are targets too: their boxes must not overlap, so a press on one is never read as the other.
  const titles = [...document.querySelectorAll('#web-results .web-result-title')].map((e) => e.getBoundingClientRect());
  const tight = titles.slice(1).filter((r, i) => r.top < titles[i].bottom).length;
  return { bad, tight, titles: titles.length, gap: titles.length > 1 ? Math.round(titles[1].top - titles[0].bottom) : null };
}
(async () => {
  const out = {};
  for (const [width, height] of [[1440, 900], [390, 844]]) {
    const phone = width < 600;
    const { page, browser } = await boot({ viewport: { width, height }, isMobile: phone, hasTouch: phone });
    await page.route('**/websearch/searxng/status*', (r) => r.fulfill({ json: { backend: 'docker', installing: false, state: 'running', responding: true } }));
    await page.route(/\/websearch\?q=/, (r) => r.fulfill({ json: { query: 'q', results: RESULTS, provider: 'searxng', answered_by: { label: 'SearXNG (local)', detail: 'x' }, requested_provider: 'auto' } }).catch(() => {}));
    await page.evaluate(async () => {
      for (const t of ['Gym plan\n\nPush day', 'Groceries\n\nMilk eggs']) await apiJson('/entries', { method: 'POST', body: JSON.stringify({ content: t, category: 'Notes' }) });
    });
    for (const t of ['dashboard', 'notes', 'chat', 'timeline', 'graph', 'documents', 'reminders', 'library']) {
      await page.evaluate((t) => { switchTab(t); }, t);
      await page.waitForTimeout(1200);
      out[`${width} ${t}`] = (await page.evaluate(survey)).bad;
    }
    await page.evaluate(() => { prefsCache.web_search_enabled = true; switchTab('chat'); toggleWebPanel(true); });
    await page.waitForTimeout(500);
    await page.fill('#web-query', 'local-first');
    await page.press('#web-query', 'Enter');
    await page.waitForTimeout(1200);
    const web = await page.evaluate(survey);
    out[`${width} web`] = web.bad;
    out[`${width} titles`] = { count: web.titles, overlapping: web.tight, gap: web.gap };
    await browser.close();
  }
  console.log(JSON.stringify(out));
})();
