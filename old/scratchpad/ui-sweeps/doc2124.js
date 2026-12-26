// L-documents-2124: phone dock chip #doc-prose size, unlabelled Edit/Read buttons, slash menu names. BASE=... node doc2124.js
const { boot } = require('./lib.js');
(async () => {
  const { browser, page } = await boot({ args: ['--disable-dev-shm-usage', '--disable-gpu'], viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true });
  const ev = (fn, a) => page.evaluate(fn, a);
  const id = await ev(async () => (await apiJson('/documents', { method: 'POST', body: JSON.stringify({ title: 'D' + Date.now(), content: 'Hello there. Their is a mistake here.\n' }) })).id);
  await ev(() => switchTab('documents')); await page.waitForTimeout(700);
  await ev((id) => loadDocuments(id), id); await page.waitForTimeout(2500);
  const out = {};
  out.chip = await ev(() => { const e = document.getElementById('doc-prose'); if (!e) return null; const r = e.getBoundingClientRect(); return { w: r.width, h: r.height, label: e.getAttribute('aria-label'), text: e.textContent.trim().slice(0, 30) }; });
  out.seg = await ev(() => [...document.querySelectorAll('#doc-view-seg button, #doc-phone-turn, .doc-phone-bar button')].map((b) => { const r = b.getBoundingClientRect(); return { id: b.id, text: b.textContent.trim().slice(0, 20), label: b.getAttribute('aria-label'), title: b.title, w: Math.round(r.width), h: Math.round(r.height), vis: r.width > 0 }; }));
  await ev(() => { const v = docSurface().view; v.focus(); v.dispatch({ changes: { from: 0, to: v.state.doc.length, insert: '/' }, selection: { anchor: 1 } }); });
  await page.waitForTimeout(600);
  out.slash = await ev(() => [...document.querySelectorAll('.cm-tooltip-autocomplete li, #doc-complete-list li, .doc-slash-menu li, [role=option]')].map((l) => l.textContent.trim().replace(/\s+/g, ' ').slice(0, 50)));
  await ev(() => { const v = docSurface().view; v.dispatch({ changes: { from: 0, to: v.state.doc.length, insert: 'Their is a mistake here. Their is another mistake in this long sentence of words and words.' } }); });
  await page.waitForTimeout(1500);
  await ev(() => document.getElementById('doc-prose').click()); await page.waitForTimeout(1200);
  const m = () => ev(() => { const j = document.querySelector('.doc-prose-jump'); const w = j.querySelector('.doc-finding-why'); return { fv: j.matches(':focus-visible'), h: w.getBoundingClientRect().height, sh: w.scrollHeight, n: w.textContent.length }; });
  const before = await m();
  await ev(() => document.querySelector('.doc-prose-jump').focus()); await page.keyboard.press('Shift+Tab'); await page.keyboard.press('Tab');
  out.why = { before, after: await m() };
  out.seg2 = await ev(() => [...document.querySelectorAll('[data-doc-view]')].map((b) => b.getAttribute('aria-label')));
  out.slashDup = await ev(() => null);
  console.log(JSON.stringify({ chip: out.chip, why: out.why, seg2: out.seg2, slash: out.slash.filter((x) => /^(Quote|Columns|Wrap in|Two columns)/.test(x)) }));
  await browser.close();
})();
