const { boot } = require('./lib.js');
(async () => {
  for (const w of [1880, 1440, 390]) {
    const { browser, page } = await boot({ viewport: { width: w, height: 900 } });
    await page.evaluate(() => switchTab('documents')); await page.waitForTimeout(3000);
    await page.evaluate(async () => { const r = await apiJson('/documents', { method: 'POST', body: JSON.stringify({ title: 'Test MD Rendering Document', content: '# Heading\n\nbody **bold**', file_type: 'md' }) }); await openDocument(r.id); }); await page.waitForTimeout(3000);
    await page.click('#doc-format-show').catch(()=>console.log('no format btn')); await page.waitForTimeout(800);
    console.log(w, JSON.stringify(await page.evaluate(() => {
      const dock = document.querySelector('.doc-dock'); const out = [];
      const items = dock.querySelectorAll('.doc-dock-identity > *, .doc-dock > *:not(.doc-dock-identity), .doc-dock > * > button, .doc-dock > * > .seg, .doc-dock > * > details > summary, #doc-view-seg');
      const seen = new Set();
      for (const c of items) { if (seen.has(c) || !c.getClientRects().length) continue; seen.add(c); const b = c.getBoundingClientRect(); out.push([c.tagName + '#' + c.id + '.' + String(c.className).slice(0, 22), Math.round(b.left), Math.round((b.top + b.height / 2) * 10) / 10, Math.round(b.height * 10) / 10]); }
      const tb = document.getElementById('doc-toolbar'); const tbr = tb.getBoundingClientRect();
      for (const k of tb.children) { if (!k.getClientRects().length) continue; const b = k.getBoundingClientRect(); out.push(['  tb:' + k.tagName + '#' + k.id + '.' + String(k.className).slice(0, 24), Math.round(b.left), Math.round((b.top + b.height / 2) * 10) / 10, Math.round(b.height * 10) / 10]); }
      out.push(['TOOLBAR ' + tb.classList.contains('is-collapsed'), Math.round(tbr.left), Math.round(tbr.top), Math.round(tbr.height)]);
      let p = dock;
      return out.map(x=>x.join(' ')).join(' | ');
    })));
    await browser.close();
  }
})();
