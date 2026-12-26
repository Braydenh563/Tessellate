// The measure behind tests/test_export_pictures_5521.py: every picture and file the app saves, saved from the running
// app, and read back from the saved bytes. Prints one JSON object. Env: BASE, SWEEPS (scratchpad/ui-sweeps), THEME, OUT.
const { boot, newBoard } = require(process.env.SWEEPS + '/lib.js');
const fs = require('fs');
const FLOW = 'flowchart LR\n  A[Collect] --> B[Sort] --> C[Post]';

//: In the page: catches what is saved, and reads a picture's size, its rim and the ink in its top band.
const harness = () => {
  const kept = [];
  window.exportsKept = kept;
  downloadBlob = (blob, filename) => kept.push({ blob, filename });
  const drawn = [];
  const make = URL.createObjectURL.bind(URL);
  URL.createObjectURL = (blob) => { if (/svg/.test(blob.type)) drawn.push(blob); return make(blob); };
  const words = (svg) => {
    const doc = new DOMParser().parseFromString(svg, 'image/svg+xml');
    const root = doc.documentElement;
    if (doc.querySelector('parsererror')) return { broken: true };
    const box = root.getAttribute('viewBox').trim().split(/[\s,]+/).map(Number);
    const texts = [...doc.querySelectorAll('text')].map((t) => t.textContent.trim()).filter(Boolean);
    //: Placed in the page to measure its words; a diagram's own words are laid out by its sheet, so only plain ones are.
    const live = document.importNode(root, true);
    live.querySelectorAll('style, metadata').forEach((el) => el.remove());
    document.body.append(live);
    const out = live.id ? [] : [...live.querySelectorAll('text')].filter((t) => t.textContent.trim()).map((t) => {
      const b = t.getBBox(), m = live.getScreenCTM().inverse().multiply(t.getScreenCTM());
      const x = [0, 1, 2, 3].map((i) => new DOMPoint(b.x + (i % 2) * b.width, b.y + (i >> 1) * b.height).matrixTransform(m));
      return { text: t.textContent, x0: Math.min(...x.map((p) => p.x)), x1: Math.max(...x.map((p) => p.x)), y0: Math.min(...x.map((p) => p.y)), y1: Math.max(...x.map((p) => p.y)) };
    });
    live.remove();
    const clipped = out.filter((t) => t.x0 < box[0] - 0.5 || t.y0 < box[1] - 0.5 || t.x1 > box[0] + box[2] + 0.5 || t.y1 > box[1] + box[3] + 0.5).map((t) => t.text);
    const clash = out.flatMap((a, i) => out.slice(i + 1).filter((b) => Math.min(a.x1, b.x1) - Math.max(a.x0, b.x0) > 1 && Math.min(a.y1, b.y1) - Math.max(a.y0, b.y0) > 3).map((b) => `${a.text} / ${b.text}`));
    return { box, texts, clipped, clash };
  };
  const pixels = async (blob) => {
    const bmp = await createImageBitmap(blob);
    const cv = Object.assign(document.createElement('canvas'), { width: bmp.width, height: bmp.height });
    const cx = cv.getContext('2d', { willReadFrequently: true });
    cx.drawImage(bmp, 0, 0);
    const { width: w, height: h } = bmp;
    const d = cx.getImageData(0, 0, w, h).data;
    const at = (x, y) => (y * w + x) * 4;
    const ground = [...d.slice(0, 4)];
    const same = (i) => Math.abs(d[i] - ground[0]) + Math.abs(d[i + 1] - ground[1]) + Math.abs(d[i + 2] - ground[2]) < 12 && d[i + 3] === ground[3];
    let rim = 0, ink = 0, light = null;
    for (let r = 0; r < 8; r += 1) {
      for (let x = 0; x < w; x += 1) rim += !same(at(x, r)) + !same(at(x, h - 1 - r));
      for (let y = 0; y < h; y += 1) rim += !same(at(r, y)) + !same(at(w - 1 - r, y));
    }
    const lum = (i) => 0.2126 * d[i] + 0.7152 * d[i + 1] + 0.0722 * d[i + 2];
    const band = Math.min(h, 110);
    let far = 0;
    for (let y = 0; y < band; y += 1) for (let x = 0; x < w; x += 1) { const i = at(x, y); if (!same(i)) { ink += 1; far = Math.max(far, Math.abs(lum(i) - lum(0))); } }
    return { w, h, ground, rim, ink, far: Math.round(far), light };
  };
  window.exportsTake = async (run, wait = 9000) => {
    kept.length = drawn.length = 0;
    await run();
    const until = Date.now() + wait;
    while (!kept.length && Date.now() < until) await new Promise((r) => setTimeout(r, 50));
    if (!kept.length) return { saved: 0 };
    const { blob, filename } = kept[0];
    const got = { saved: kept.length, filename, type: blob.type };
    if (/svg/.test(blob.type)) Object.assign(got, words(await blob.text()));
    else if (/image/.test(blob.type)) {
      Object.assign(got, await pixels(blob));
      const svg = drawn.at(-1);
      if (svg) got.drawing = words(await svg.text());
    } else if (!/pdf|zip|officedocument/.test(blob.type)) got.text = (await blob.text()).slice(0, 60000);
    const bytes = new Uint8Array(await blob.arrayBuffer());
    let s = ''; for (let i = 0; i < bytes.length; i += 8192) s += String.fromCharCode(...bytes.subarray(i, i + 8192));
    got.b64 = btoa(s);
    return got;
  };
};

(async () => {
  const { browser, page } = await boot({ viewport: { width: 1440, height: 900 }, serviceWorkers: 'block' });
  const errors = [];
  page.on('pageerror', (error) => errors.push(error.message));
  //: The saving code is a lazy piece, so it is in before its last step is caught.
  await page.evaluate(() => ensureModule('skills'));
  await page.evaluate(harness);
  const out = {};
  const only = process.env.ONLY ? process.env.ONLY.split(',') : null;
  const step = async (name, fn, arg) => {
    if (only && !only.some((o) => name.startsWith(o))) return;
    const got = await page.evaluate(fn, arg).catch((error) => ({ error: String(error).slice(0, 300) }));
    if (got.b64 && process.env.OUT) fs.writeFileSync(`${process.env.OUT}/${name}.${got.filename.split('.').pop()}`, Buffer.from(got.b64, 'base64'));
    delete got.b64;
    out[name] = got;
    if (process.env.LOUD) console.error(name, Math.round(process.uptime()), got.error || got.filename || 'nothing saved');
  };
  const press = `(label) => { const b = [...document.querySelectorAll('.menu-item, button')].filter((n) => n.textContent.trim().includes(label)); b.at(-1).click(); }`;

  // --- charts -----------------------------------------------------------------
  await page.evaluate(async () => { await ensureModule('askHistory'); await ensureModule('chartMaker'); });
  const chart = async ([data, how]) => {
    const host = document.createElement('div');
    host.className = 'ask-chart';
    document.body.append(host);
    if (typeof data === 'string') drawAskChart.maker.render(host, data); else drawAskChart(host, data);
    const got = await exportsTake(() => {
      const buttons = [...host.querySelectorAll('.menu-item, .ask-chart-head button')];
      (buttons.find((b) => b.textContent.includes(how)) || buttons.find((b) => /Save as PNG/.test(b.textContent))).click();
    });
    host.remove();
    return got;
  };
  const months = Array.from({ length: 12 }, (_, i) => ({ label: `2026-${String(i + 1).padStart(2, '0')}`, value: 120 + ((i * 37) % 90) }));
  await step('chart-chat', chart, [{ title: 'Notes per category, 2026', kind: 'bar', by: 'category', total: 61, rows: [['Work and clients', 24], ['Household paperwork', 17], ['Reading', 12], ['Health', 8]].map(([label, value]) => ({ label, value })) }, 'PNG']);
  await step('chart-line', chart, [{ title: 'Notes per month, 2026', kind: 'line', by: 'month', total: 1900, rows: months }, 'PNG']);
  await step('chart-two', chart, [{ title: 'Blood pressure', kind: 'line', by: 'day', floor: true, columns: ['When', 'Blood pressure'], source: 'from 4 notes', rows: [[1, 128, 82], [8, 124, 80], [15, 131, 85], [22, 122, 79]].map(([d, value, value2]) => ({ label: `2026-11-${String(d).padStart(2, '0')}`, value, value2, text: `${value}/${value2}` })) }, 'PNG']);
  await step('chart-pie', chart, [{ title: 'Notes by category', kind: 'pie', by: 'category', total: 40, rows: [{ label: 'Work', value: 20, colour: '#4477aa' }, { label: 'Home', value: 12, colour: '#cc6677' }, { label: 'Reading and research', value: 8, colour: '#228833' }] }, 'PNG']);
  const block = 'title: Hours \u8a18\u9332 & rest\nkind: bar\nDay, Hours\nMonday morning, 3\nTuesday, 5\nWednesday, 4';
  await step('maker-png', chart, [block, 'PNG']);
  await step('maker-svg', chart, [block, 'SVG']);
  await step('maker-csv', chart, [block, 'CSV']);
  await step('maker-untitled', chart, ['Mon, 3\nTue, 5', 'SVG']);

  // --- diagrams ---------------------------------------------------------------
  const diagram = async ([source, how, name]) => {
    await ensureModule('library'); await ensureModule('diagramEmbed');
    return exportsTake(() => diagramModel.embed.out(how, source, name));
  };
  await step('diagram-png', diagram, [FLOW, 'png', 'Order desk']);
  await step('diagram-svg', diagram, [FLOW, 'svg', 'Order desk']);
  await step('diagram-own', diagram, [`---\ntitle: How orders move\n---\n${FLOW}`, 'svg', 'Order desk']);
  await step('diagram-sequence', diagram, ['sequenceDiagram\n  Ann->>Bob: Hello', 'png', 'Greeting']);
  const inNote = async (md) => {
    await ensureModule('mermaid');
    const host = Object.assign(document.createElement('div'), { className: 'answer' });
    document.body.append(host);
    renderMarkdown(host, md);
    for (let i = 0; i < 200 && !host.querySelector('.md-mermaid-menu'); i += 1) await new Promise((r) => setTimeout(r, 50));
    const got = await exportsTake(() => [...host.querySelectorAll('.md-mermaid-menu .menu-item')].find((b) => /\.svg/.test(b.textContent)).click());
    host.remove();
    return got;
  };
  await step('diagram-fence', inNote, '## How an order moves\n\n```mermaid\n' + FLOW + '\n```');
  await step('diagram-nameless', inNote, '```mermaid\n' + FLOW + '\n```');

  // --- tables and answers -----------------------------------------------------
  const table = async (md) => {
    const host = document.createElement('div');
    document.body.append(host);
    renderMarkdown(host, md);
    await ensureModule('tableBlock');
    for (let i = 0; i < 100 && !host.querySelector('.code-actions .menu-item'); i += 1) await new Promise((r) => setTimeout(r, 50));
    const got = await exportsTake(() => [...host.querySelectorAll('.menu-item')].find((b) => /CSV/.test(b.textContent)).click());
    host.remove();
    return got;
  };
  await step('table', table, '## Trip costs\n\n| Item | Cost |\n| --- | --- |\n| Train | 40 |');
  await step('chat', async () => {
    const before = { turns: chatConv.turns, title: $('chat-title').textContent };
    chatConv.turns = [{ question: 'Q', answer: 'A' }];
    $('chat-title').textContent = '\u65c5\u884c plans';
    const got = await exportsTake(async () => {
      chatCopyDoor('save');
      for (let i = 0; i < 100 && !document.querySelector('.chat-copy-card'); i++) await new Promise((r) => setTimeout(r, 100));
      [...document.querySelectorAll('.chat-copy-card button')].find((b) => b.textContent.trim() === 'Save').click();
    });
    chatConv.turns = before.turns; $('chat-title').textContent = before.title;
    return got;
  });
  await step('word', async () => {
    await ensureModule('library'); await lazyScript('/js/documents-word.js');
    return exportsTake(() => docWordExport.save('Quarter plan', 'Only a line of text.'));
  });

  // --- the sketch -------------------------------------------------------------
  await step('sketch', async () => {
    await ensureModule('sketchPad');
    const canvas = Object.assign(document.createElement('canvas'), { width: 400, height: 300 });
    const cx = canvas.getContext('2d'); cx.fillStyle = '#fff'; cx.fillRect(0, 0, 400, 300); cx.fillStyle = '#c00'; cx.fillRect(0, 0, 400, 40);
    const blob = await new Promise((r) => canvas.toBlob(r, 'image/png'));
    return exportsTake(() => SketchParts.host().download(blob, 'Garden layout\nThe beds by the wall'));
  });

  // --- the graph, Statistics ---------------------------------------------------
  if (process.env.SEED) await page.evaluate(async () => {
    for (const [i, category] of ['Work', 'Home', 'Reading', 'Work'].entries()) {
      await apiJson('/entries', { method: 'POST', body: JSON.stringify({ content: `Export note ${i + 1} about the garden wall and the [[Export note ${((i + 1) % 4) + 1}]]`, category }) });
    }
  });
  if (!only || only.some((o) => 'graph'.startsWith(o))) {
    await page.evaluate(() => switchTab('graph'));
    await page.waitForFunction(() => { const c = document.getElementById('graph-canvas'); return c && !c.classList.contains('hidden') && typeof graphNodesRef !== 'undefined' && graphNodesRef?.length; }, null, { timeout: 30000 }).catch(() => {});
    await page.waitForTimeout(2500);
    await step('graph', () => exportsTake(() => exportGraphPng()));
  }
  if (!only || only.some((o) => 'statistics'.startsWith(o))) {
    //: The days the test dates its notes on, so nothing here moves with the calendar: under a month is drawn as bars, half
    //: a year as the grid of days.
    const over = async (from, to) => {
      await page.evaluate(async ([a, b]) => {
        prefs.setJSON('stats-view', { period: 'range', from: a, to: b });
        await ensureModule('statistics'); await openStatistics();
      }, [from, to]);
      await page.waitForSelector('.stats-section .ask-chart-svg, .stats-section .heatmap', { timeout: 8000 }).catch(() => {});
      await page.waitForTimeout(400);
    };
    const picture = () => exportsTake(async () => {
      const row = () => [...document.querySelectorAll('.menu-item')].find((b) => /Save as a picture/.test(b.textContent));
      if (!row()) document.querySelector('.stats-card .menu-toggle, .stats-card [aria-haspopup="menu"]').click();
      await new Promise((done) => setTimeout(done, 200));
      row().click();
    });
    await over('2026-03-01', '2026-03-20');
    await step('statistics', picture);
    await page.keyboard.press('Escape');
    await page.waitForFunction(() => !document.querySelector('.stats-section'), null, { timeout: 4000 }).catch(() => {});
    await over('2026-01-05', '2026-06-30');
    await step('statistics-year', picture);
    await page.keyboard.press('Escape');
  }

  // --- the board and the map ----------------------------------------------------
  if (!only || only.some((o) => 'board'.startsWith(o) || o.startsWith('board'))) {
    await newBoard(page, 'Launch plan', 'board');
    await page.keyboard.press('Escape');
    await page.evaluate(async () => {
      for (const [x, text] of [[100, 'First box'], [420, 'Second box']]) {
        await api('/whiteboard/objects', { method: 'POST', body: JSON.stringify({ kind: 'text', board_id: window.currentBoardId, x, y: 100, width: 200, height: 80, data: { content: text } }) });
      }
      await fetchWhiteboardState();
      renderWhiteboardNow();
    });
    await page.waitForTimeout(500);
    const pick = async (value) => {
      const got = await exportsTake(async () => {
        document.querySelectorAll('.wb-export-overlay').forEach((n) => n.remove());
        wbExportBoard();
        document.querySelector(`.wb-export-overlay [data-value="${value}"]`).click();
        const said = document.querySelector('.wb-export-overlay .wb-export-said')?.textContent;
        window.exportSaid = said;
        document.getElementById('wb-export-go').click();
      });
      return { ...got, said: window.exportSaid };
    };
    for (const value of ['png', 'svg', 'jpg', 'webp', 'pdf', 'html', 'folder']) await step(`board-${value}`, pick, value);
    await page.evaluate(() => prefs.setJSON('wb-export-png', { title: false }));
    await step('board-switched-off', pick, 'svg');
    await page.evaluate(() => prefs.setJSON('wb-export-png', {}));
  }
  out.theme = await page.evaluate(() => document.documentElement.dataset.theme);
  out.errors = errors;
  console.log(JSON.stringify(out));
  await browser.close();
})().catch((error) => { console.error(error); process.exit(1); });
