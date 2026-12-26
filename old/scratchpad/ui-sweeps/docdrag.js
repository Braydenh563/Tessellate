// L-documents-176: one row of each kind (.md, .py, .mmd) from the documents
// sidebar's Recent list and the Library file list, dragged to the tray, a note
// and a board. Reports numbers. BASE=http://127.0.0.1:8781 SCRATCH=<dir> node docdrag.js
const { boot } = require('./lib.js');
const say = (k, v) => console.log(k.padEnd(46), JSON.stringify(v));
const KINDS = [['md', 'Drag notes md'], ['py', 'drag_script'], ['mmd', 'Drag flow']];

//: The tray is in the bar while a card is carried (behind the ⋯ at rest), so its place is read as it is then.
async function box(page, sel, nth = 0) {
  return page.evaluate(([sel, nth]) => { const root = document.documentElement; const carried = root.classList.contains('obj-dragging'); root.classList.add('obj-dragging'); const r = [...document.querySelectorAll(sel)].filter((e) => e.offsetParent)[nth].getBoundingClientRect(); root.classList.toggle('obj-dragging', carried); return { x: r.left + r.width / 2, y: r.top + r.height / 2 }; }, [sel, nth]);
}
async function rowAt(page, sel, want) {
  const i = await page.evaluate(([sel, want]) => [...document.querySelectorAll(sel)].filter((e) => e.offsetParent).findIndex((e) => (e.dataset.obj || e.querySelector('[data-obj]')?.dataset.obj) === want), [sel, want]);
  return i < 0 ? null : box(page, sel, i);
}
async function press(page, from) { await page.mouse.move(from.x, from.y); await page.mouse.down(); await page.waitForTimeout(320); await page.mouse.move(from.x + 8, from.y + 8, { steps: 3 }); }
async function held(page) { return page.evaluate(() => JSON.parse(sessionStorage.getItem('obj-tray') || '[]').map((r) => r.kind + ':' + r.id)); }

(async () => {
  const { browser, page } = await boot();
  const ids = await page.evaluate(async (kinds) => {
    const out = {};
    for (const [ft, title] of kinds) {
      const r = await (await api('/documents', { method: 'POST', body: JSON.stringify({ title, content: ft === 'py' ? 'print(1)\n' : ft === 'mmd' ? 'graph TD\n A-->B\n' : '# hi\n', file_type: ft }) })).json();
      out[ft] = r.id;
    }
    out.note = (await (await api('/entries', { method: 'POST', body: JSON.stringify({ content: 'Drop target note' }) })).json()).id;
    out.board = (await (await api('/whiteboard/boards', { method: 'POST', body: JSON.stringify({ name: 'Drop board', type: 'board' }) })).json()).id;
    return out;
  }, KINDS);
  say('seeded', ids);
  await page.waitForFunction(() => window.OBJ_RENDERERS?.tray?.sweep, null, { timeout: 15000 });
  const surfaces = {
    recent: { sel: '#doc-list > li.doc-item', open: async () => { await page.evaluate(() => switchTab('documents')); await page.waitForTimeout(1500); } },
    files: { sel: '#library-docs-list > li, #library-docs-list .doc-list-item', open: async () => { await page.evaluate(() => { switchTab('library'); }); await page.waitForTimeout(800); await page.evaluate(() => document.querySelector('#library-subtabs [data-target="library-view-docs"]').click()); await page.waitForTimeout(1800); } },
  };
  for (const [sname, s] of Object.entries(surfaces)) {
    for (const [ft, title] of KINDS) {
      const want = `document:${ids[ft]}`;
      await page.evaluate(() => { sessionStorage.removeItem('obj-tray'); OBJ_RENDERERS.tray.sweep.clear(); });
      // 1. tray
      await s.open();
      const idx = await page.evaluate(([sel, want]) => [...document.querySelectorAll(sel)].filter((e) => e.offsetParent).findIndex((e) => (e.dataset.obj || e.querySelector('[data-obj]')?.dataset.obj) === want), [s.sel, want]);
      say(`${sname} .${ft}: row index`, idx);
      if (idx < 0) continue;
      const row = await box(page, s.sel, idx);
      const tray = await box(page, '#status-tray');
      await press(page, row);
      await page.mouse.move(tray.x, tray.y, { steps: 14 }); await page.waitForTimeout(150);
      await page.mouse.up(); await page.waitForTimeout(400);
      say(`${sname} .${ft}: tray holds`, await held(page));
      // 2. note: open the note editor, hover the Notes tab on the way
      await page.evaluate((id) => { switchTab('notes'); return openNoteEditor(id); }, ids.note); await page.waitForTimeout(1200);
      await s.open();
      const row2 = await rowAt(page, s.sel, want);
      await press(page, row2);
      const notesTab = await box(page, '#tab-btn-notes');
      await page.mouse.move(notesTab.x, notesTab.y, { steps: 12 }); await page.waitForTimeout(900);
      const FIELD = '#entry-list .cm-editor, #note-form .cm-editor, .cm-editor';
      const field = await page.evaluate((sel) => { const f = [...document.querySelectorAll(sel)].find((e) => e.offsetParent); if (!f) return null; const r = f.getBoundingClientRect(); return { x: r.left + r.width / 2, y: r.top + r.height / 2 }; }, FIELD);
      say(`${sname} .${ft}: note editor found`, Boolean(field));
      if (field) {
        await page.mouse.move(field.x, field.y, { steps: 10 }); await page.waitForTimeout(150);
        await page.mouse.up(); await page.waitForTimeout(500);
        say(`${sname} .${ft}: note text`, await page.evaluate((sel) => [...document.querySelectorAll(sel)].find((e) => e.offsetParent)?.querySelector('.cm-content')?.textContent, FIELD));
      } else await page.mouse.up();
      // 3. board: Documents sits under the Library tab, so a hover cannot reach the board; the row goes to the tray (step 1) and the tray item to the board.
      await page.evaluate((id) => { switchTab('library'); return openWhiteboardBoard(id); }, ids.board); await page.waitForTimeout(1500);
      const before = await page.evaluate(() => document.querySelectorAll('#whiteboard-container [data-wb-id], #whiteboard-container .wb-object, #whiteboard-container svg > g > *').length);
      if (await page.evaluate(() => document.getElementById('obj-tray').classList.contains('hidden'))) { await page.evaluate(() => document.getElementById('status-tray').click()); await page.waitForTimeout(500); }
      const item = await box(page, '#obj-tray .obj-tray-item .obj-tray-use');
      await press(page, item);
      const cv = await box(page, '#whiteboard-container');
      await page.mouse.move(cv.x, cv.y, { steps: 10 }); await page.waitForTimeout(150);
      await page.mouse.up(); await page.waitForTimeout(900);
      const after = await page.evaluate(() => document.querySelectorAll('#whiteboard-container [data-wb-id], #whiteboard-container .wb-object, #whiteboard-container svg > g > *').length);
      say(`${sname} .${ft}: board elements before/after`, [before, after]);
      say(`${sname} .${ft}: board text`, await page.evaluate(() => [...document.querySelectorAll('#whiteboard-container text, #whiteboard-container .wb-text')].map((e) => e.textContent).filter(Boolean).slice(-2)));
    }
  }
  await browser.close();
})().catch((e) => { console.error(e); process.exit(1); });
