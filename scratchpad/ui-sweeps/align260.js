// L-documents-260: align a paragraph through the formatting bar, then measure Live, Read, the saved Markdown and a video link.
//   BASE=http://127.0.0.1:8791 node align260.js
const { boot } = require('./lib.js');
(async () => {
  const { browser, page } = await boot({ viewport: { width: 1440, height: 900 } });
  const ev = (fn, arg) => page.evaluate(fn, arg);
  const st = Date.now();
  const id = await ev(async (st) => (await apiJson('/documents', { method: 'POST', body: JSON.stringify({ title: 'Align ' + st, content: '# Title\n\nFirst paragraph here.\n\nSecond one\nover two lines.\n\n- a list item\n', file_type: 'md' }) })).id, st);
  await ev(() => switchTab('documents')); await page.waitForTimeout(800);
  await ev((id) => loadDocuments(id), id); await page.waitForTimeout(2000);
  const out = {};
  // caret in the first paragraph, then the bar's own menu row
  await ev(() => { const b = docSurface(); const at = b.value.indexOf('First') + 3; b.focus(); b.setSelectionRange(at, at); });
  if (!await ev(() => document.querySelector('#doc-toolbar-align > summary').offsetParent)) await ev(() => toggleDocToolbar()); await page.waitForTimeout(500);
  await page.click('#doc-toolbar-align > summary');
  out.menuRows = await ev(() => [...document.querySelectorAll('#doc-toolbar-align [data-md]')].map((b) => b.textContent.trim()));
  await page.click('#doc-toolbar-align [data-md="align-center"]');
  await page.waitForTimeout(600);
  out.saved = await ev(() => docText());
  out.liveAlign = await ev(() => { const l = document.querySelector('.cm-md-align-center'); return l ? getComputedStyle(l).textAlign : null; });
  // two-line paragraph to the right via the palette command, then the list is refused
  await ev(() => { const b = docSurface(); const at = b.value.indexOf('Second') + 2; b.focus(); b.setSelectionRange(at, at); });
  await ev(() => applyMarkdown('align-right')); await page.waitForTimeout(400);
  await ev(() => { const b = docSurface(); const at = b.value.indexOf('a list') + 2; b.focus(); b.setSelectionRange(at, at); });
  const before = await ev(() => docText());
  await ev(() => applyMarkdown('align-justify')); await page.waitForTimeout(300);
  out.listUntouched = before === await ev(() => docText());
  out.toast = await ev(() => document.querySelector('.toast')?.textContent || null);
  out.savedAll = await ev(() => docText());
  await ev(() => applyMarkdown('align-left'));
  await page.waitForTimeout(200);
  await ev(() => { const b = docSurface(); const at = b.value.indexOf('First') + 3; b.setSelectionRange(at, at); applyMarkdown('align-left'); });
  out.afterLeft = await ev(() => docText());
  await ev(() => { const b = docSurface(); const at = b.value.indexOf('First') + 3; b.setSelectionRange(at, at); applyMarkdown('align-center'); });
  await ev(() => setDocView('rendered')); await page.waitForTimeout(900);
  out.read = await ev(() => [...document.querySelectorAll('#doc-preview p[align]')].map((p) => [p.getAttribute('align'), getComputedStyle(p).textAlign, p.textContent.slice(0, 20)]));
  // video link
  await ev(() => setDocView('live')); await page.waitForTimeout(500);
  await ev(() => { const b = docSurface(); b.focus(); const at = b.value.length; b.setSelectionRange(at, at); const t = b.value; b.value = t + '\n[clip](/media/sample.mp4)\n'; markDocDirty(); renderDocPreview(); });
  await ev(() => setDocView('rendered')); await page.waitForTimeout(900);
  out.video = await ev(() => { const v = document.querySelector('#doc-preview .doc-video video'); return v ? { controls: v.controls, src: v.getAttribute('src') } : null; });
  await ev(() => saveDocument()); await page.waitForTimeout(800);
  out.server = (await ev((id) => apiJson('/documents/' + id), id)).content;
  console.log(JSON.stringify(out, null, 1));
  await browser.close();
})();
