// The browser half of tests/test_extras_live_c.py: each scenario drives the real app and
// prints one JSON object of measurements. Env: BASE, SWEEPS (scratchpad/ui-sweeps), SCENARIO.
const { boot } = require(process.env.SWEEPS + '/lib.js');

//: A silent mono 16-bit wav with `bytes` of samples, as plain numbers for page.evaluate (the CSP refuses eval).
function WAV(bytes) {
  const view = new DataView(new ArrayBuffer(44 + bytes));
  const text = (at, str) => [...str].forEach((c, i) => view.setUint8(at + i, c.charCodeAt(0)));
  text(0, 'RIFF'); view.setUint32(4, 36 + bytes, true); text(8, 'WAVEfmt ');
  view.setUint32(16, 16, true); view.setUint16(20, 1, true); view.setUint16(22, 1, true);
  view.setUint32(24, 8000, true); view.setUint32(28, 16000, true); view.setUint16(32, 2, true); view.setUint16(34, 16, true);
  text(36, 'data'); view.setUint32(40, bytes, true);
  return [...new Uint8Array(view.buffer)];
}

const SCENARIOS = {
  //: L-world-class-939: Escape and Skip while the recovery key is being made.
  async recoveryHold(page) {
    let posted = 0;
    await page.route('**/auth/recovery-key', async (route) => {
      posted += 1;
      await new Promise((r) => setTimeout(r, 1500));
      await route.continue();
    });
    const open = () => page.evaluate(() => document.getElementById('recovery-key-dialog')?.open || false);
    await page.evaluate(() => { offerRecoveryKey('testpassword123'); });
    await page.waitForFunction(() => document.getElementById('recovery-key-dialog')?.open, null, { timeout: 15000 });
    await page.click('#recovery-key-make');
    await page.waitForTimeout(150);
    await page.keyboard.press('Escape');
    await page.waitForTimeout(100);
    const afterEscape = await open();
    await page.evaluate(() => document.getElementById('recovery-key-skip').click());
    await page.evaluate(() => document.querySelector('#recovery-key-dialog [data-close-dialog]').click());
    const afterSkip = await open();
    await page.waitForTimeout(2200);
    const shown = await page.evaluate(() => ({
      open: document.getElementById('recovery-key-dialog').open,
      key: document.getElementById('recovery-key-value').textContent.length,
      toasts: [...document.querySelectorAll('.toast')].map((t) => t.textContent.trim()),
    }));
    // A plain close works again once the request has settled.
    await page.evaluate(() => document.getElementById('recovery-key-done').click());
    const closedAfter = !(await open());
    return { posted, afterEscape, afterSkip, shown, closedAfter };
  },
  //: L-world-class-940: a voice take with enhancement on (the default) and no Voice notes add-on.
  async oneTakeOneRow(page) {
    const before = (await page.evaluate(() => apiJson('/recordings'))).recordings.length;
    await page.evaluate(() => openMeetingRecorder());
    await page.waitForFunction(() => !document.getElementById('meeting-overlay')?.classList.contains('hidden'), null, { timeout: 15000 });
    await page.fill('#meeting-title', 'Lane take');
    await page.click('#meeting-record');
    await page.waitForTimeout(2500);
    await page.click('#meeting-record');
    await page.waitForFunction(() => ['saved', 'review'].includes(document.getElementById('meeting-card').dataset.state), null, { timeout: 30000 });
    await page.waitForTimeout(800);
    const list = (await page.evaluate(() => apiJson('/recordings'))).recordings;
    return { before, after: list.length, state: await page.evaluate(() => document.getElementById('meeting-card').dataset.state), titles: list.map((r) => r.title) };
  },
  //: L-world-class-941: first-run answers are bookkeeping, never a settings change with an Undo.
  async flagsQuiet(page) {
    await page.evaluate(() => apiJson('/preferences'));
    await page.evaluate(() => apiJson('/update/choice', { method: 'POST', body: JSON.stringify({ check: false }) }));
    await page.evaluate(() => apiJson('/preferences', { method: 'PUT', body: JSON.stringify({ semantic_auto_install: false }) }));
    await page.waitForTimeout(1500);
    return page.evaluate(() => ({
      toasts: [...document.querySelectorAll('.toast')].map((t) => t.textContent.trim()),
      history: (prefs.json('settingsHistory', []) || []).map((c) => c.label),
    }));
  },
  //: L-world-class-945: geometry read inside the tour's key and scroll handlers (a forced layout per press).
  async tourKeys(page) {
    await page.evaluate(() => openTour('basics'));
    const settle = () => page.waitForFunction(
      () => openTour.inspect().run && document.getElementById('tour-card').getAttribute('aria-busy') !== 'true',
      null, { timeout: 10000 });
    await settle();
    await page.waitForTimeout(300);
    const presses = [];
    for (const key of ['ArrowRight', 'ArrowRight', 'ArrowLeft', 'ArrowRight', 'scroll']) {
      presses.push(await page.evaluate((key) => {
        const proto = Element.prototype;
        const real = proto.getBoundingClientRect;
        const top = Object.getOwnPropertyDescriptor(proto, 'scrollTop');
        let reads = 0;
        proto.getBoundingClientRect = function () { reads += 1; return real.call(this); };
        Object.defineProperty(proto, 'scrollTop', { configurable: true, get() { reads += 1; return top.get.call(this); }, set(v) { top.set.call(this, v); } });
        const was = openTour.inspect().run.index;
        const t0 = performance.now();
        try {
          if (key === 'scroll') window.dispatchEvent(new Event('scroll'));
          else document.dispatchEvent(new KeyboardEvent('keydown', { key, bubbles: true }));
        } finally {
          proto.getBoundingClientRect = real;
          Object.defineProperty(proto, 'scrollTop', top);
        }
        return { key, reads, ms: Math.round(performance.now() - t0), was, now: openTour.inspect().run.index };
      }, key));
      await settle();
      await page.waitForTimeout(250);
    }
    const end = await page.evaluate(() => ({ index: openTour.inspect().run.index, busy: document.getElementById('tour-card').getAttribute('aria-busy') }));
    await page.evaluate(() => document.getElementById('tour-close').click());
    return { presses, end };
  },
  //: L-world-class-944: the tour left the person on its last step's tab and Notes section.
  async tourReturns(page) {
    const where = () => page.evaluate(() => ({
      tab: document.querySelector('#tab-bar [role="tab"].active')?.dataset?.tab,
      section: activeNotesSection(),
    }));
    const walk = async (section, start, presses, close) => {
      await page.evaluate(async ([tab, sub]) => {
        await switchTab(tab);
        if (sub) showNotesSection(sub);
      }, start);
      await page.waitForTimeout(600);
      const before = await where();
      await page.evaluate((id) => openTour(id), section);
      const settle = () => page.waitForFunction(
        () => !openTour.inspect().run || document.getElementById('tour-card').getAttribute('aria-busy') !== 'true',
        null, { timeout: 10000 });
      await settle();
      for (let i = 0; i < presses; i += 1) {
        await page.keyboard.press('ArrowRight');
        await page.waitForTimeout(80);
        await settle();
      }
      const during = await where();
      if (close === 'escape') await page.keyboard.press('Escape');
      else await page.evaluate(() => document.getElementById('tour-close').click());
      await page.waitForTimeout(900);
      return { before, during, after: await where() };
    };
    return {
      basics: await walk('basics', ['dashboard', null], 9, 'escape'),
      notes: await walk('notes', ['notes', 'questions'], 4, 'close'),
    };
  },
  //: L-world-class-935: focus fell to the page body after Stop in the recorder and after Delete (and its Undo) on a recording.
  async focusAfterActs(page) {
    const focused = () => page.evaluate(() => {
      const el = document.activeElement;
      return el === document.body || !el ? 'BODY' : `${el.tagName}#${el.id}.${el.className}|${el.closest('.recording-row')?.dataset.recordingId || ''}`;
    });
    await page.evaluate(() => openMeetingRecorder());
    await page.waitForFunction(() => !document.getElementById('meeting-overlay')?.classList.contains('hidden'), null, { timeout: 15000 });
    await page.focus('#meeting-record');
    await page.keyboard.press('Enter');
    await page.waitForTimeout(2000);
    await page.focus('#meeting-record');
    await page.keyboard.press('Enter');
    await page.waitForFunction(() => document.getElementById('meeting-card').dataset.state === 'transcribing', null, { timeout: 10000 }).catch(() => {});
    const whileSaving = await focused();
    await page.waitForFunction(() => ['saved', 'review'].includes(document.getElementById('meeting-card').dataset.state), null, { timeout: 30000 });
    await page.waitForTimeout(400);
    const afterStop = await focused();
    await page.keyboard.press('Escape');
    await page.waitForTimeout(400);
    // Two more recordings, so a deleted row has a neighbour.
    await page.evaluate(async (wav) => {
      for (const title of ['Focus two', 'Focus three']) {
        const row = await apiJson('/recordings', { method: 'POST', body: JSON.stringify({ title, mime: 'audio/wav' }) });
        const form = new FormData();
        form.append('file', new Blob([new Uint8Array(wav)], { type: 'audio/wav' }), 'a.wav');
        form.append('duration_ms', '1000');
        await api.upload(`/recordings/${row.id}/chunk`, form);
        await apiJson(`/recordings/${row.id}/finish`, { method: 'POST', body: JSON.stringify({ duration_ms: 1000 }) });
      }
    }, WAV(16000));
    await page.evaluate(() => MeetingsKit.openRecordings());
    await page.waitForFunction(() => document.querySelectorAll('#recordings-list .recording-row').length >= 3, null, { timeout: 15000 });
    await page.waitForTimeout(500);
    const firstId = await page.evaluate(() => document.querySelector('#recordings-list .recording-row').dataset.recordingId);
    const opener = `#recordings-list .recording-row[data-recording-id="${firstId}"] .menu-wrap > button`;
    await page.focus(opener);
    await page.keyboard.press('Enter');
    await page.waitForTimeout(300);
    const item = page.locator('.action-menu:not(.hidden) [role="menuitem"]', { hasText: 'Move to bin' });
    await item.focus();
    await page.keyboard.press('Enter');
    await page.waitForFunction((id) => !document.querySelector(`#recordings-list [data-recording-id="${id}"]`), firstId, { timeout: 10000 });
    await page.waitForTimeout(500);
    const afterDelete = await focused();
    await page.locator('.toast button', { hasText: 'Undo' }).first().focus();
    await page.keyboard.press('Enter');
    await page.waitForFunction((id) => document.querySelector(`#recordings-list [data-recording-id="${id}"]`), firstId, { timeout: 10000 });
    await page.waitForTimeout(500);
    const afterUndo = await focused();
    return { whileSaving, afterStop, afterDelete, afterUndo, firstId };
  },
  //: L-world-class-947: the End slider short of a 4950 ms take, Save offered with nothing trimmed, a sticky error style.
  async trimSheet(page) {
    await page.evaluate(() => ensureModule('meetings'));
    const rec = await page.evaluate(async (wav) => {
      const row = await apiJson('/recordings', { method: 'POST', body: JSON.stringify({ title: 'Trim me', mime: 'audio/wav' }) });
      const form = new FormData();
      form.append('file', new Blob([new Uint8Array(wav)], { type: 'audio/wav' }), 'a.wav');
      form.append('duration_ms', '4950');
      await api.upload(`/recordings/${row.id}/chunk`, form);
      await apiJson(`/recordings/${row.id}/finish`, { method: 'POST', body: JSON.stringify({ duration_ms: 4950 }) });
      return (await apiJson('/recordings')).recordings.find((r) => r.id === row.id);
    }, WAV(79200));
    await page.evaluate((rec) => MeetingsKit.recordingMenu(rec).find((item) => /Trim/.test(item.label)).run(), rec);
    await page.waitForSelector('#recording-trim-save', { timeout: 10000 });
    const read = () => page.evaluate(() => ({
      end: document.getElementById('recording-trim-end')?.value,
      endShown: [...document.querySelectorAll('.recording-trim-at')].map((o) => o.textContent),
      save: document.getElementById('recording-trim-save').disabled,
      status: document.querySelector('.recording-trim .status')?.textContent,
      error: document.querySelector('.recording-trim .status')?.classList.contains('error'),
    }));
    const opened = await read();
    // To the far right with the keyboard: the End slider's last stop.
    await page.focus('#recording-trim-start');
    await page.keyboard.press('ArrowRight');
    const startMoved = await read();
    await page.focus('#recording-trim-end');
    await page.keyboard.press('End');
    const endAtEnd = await read();
    // An end before the start is an error; a later valid choice clears its style.
    await page.evaluate(() => {
      const end = document.getElementById('recording-trim-end');
      end.value = '0';
      end.dispatchEvent(new Event('input'));
    });
    const bad = await read();
    await page.evaluate(() => {
      const end = document.getElementById('recording-trim-end');
      end.value = '3000';
      end.dispatchEvent(new Event('input'));
    });
    const good = await read();
    const posted = [];
    await page.route('**/recordings/*/trim', async (route) => {
      posted.push(JSON.parse(route.request().postData()));
      await route.fulfill({ status: 500, contentType: 'application/json', body: JSON.stringify({ detail: 'No room to write the trim.' }) });
    });
    await page.evaluate(() => {
      const end = document.getElementById('recording-trim-end');
      end.value = end.max;
      end.dispatchEvent(new Event('input'));
    });
    await page.click('#recording-trim-save');
    await page.waitForTimeout(600);
    const failed = await read();
    await page.evaluate(() => {
      const start = document.getElementById('recording-trim-start');
      start.value = '200';
      start.dispatchEvent(new Event('input'));
    });
    const after = await read();
    return { duration: rec.duration_ms, opened, startMoved, endAtEnd, bad, good, posted, failed, after };
  },
  //: L-world-class-948: a required name cleared and Enter left the dialog open with no message on the page.
  async promptBlank(page) {
    await page.evaluate(() => { window.__answer = promptDialog('Name this recording', 'Take one', { confirmLabel: 'Rename', required: true }).then((a) => (window.__answered = a)); });
    await page.waitForSelector('.prompt-card input', { timeout: 5000 });
    await page.fill('.prompt-card input', '   ');
    await page.keyboard.press('Enter');
    await page.waitForTimeout(200);
    const said = () => page.evaluate(() => {
      const card = document.querySelector('.prompt-card');
      const lines = [...(card?.querySelectorAll('[role="alert"], .status') || [])].filter((el) => el.getBoundingClientRect().height > 0 && el.textContent.trim());
      const input = card?.querySelector('input');
      return { open: Boolean(card), lines: lines.map((el) => el.textContent.trim()), described: Boolean(input && lines.some((el) => (input.getAttribute('aria-describedby') || '').split(' ').includes(el.id))) };
    });
    const blank = await said();
    await page.keyboard.type('Interview');
    const typing = await said();
    await page.keyboard.press('Enter');
    await page.waitForTimeout(200);
    return { blank, typing, answered: await page.evaluate(() => window.__answered) };
  },
  //: L-world-class-936: the tour's step is announced; on a phone the chips under a Statistics chart take
  //: the press (audit 1031 Z5) at the 44 px floor; on a tablet a dense chart's mark is a 44 px target and
  //: a pointer between two marks picks the nearer; a link-styled button is at least 24 px high.
  async recordingsLayout(page) {
    // Five recordings, then one redraw of the list with every layout read and canvas write logged in order.
    await page.evaluate(async (wav) => {
      for (let i = 0; i < 5; i += 1) {
        const row = await apiJson('/recordings', { method: 'POST', body: JSON.stringify({ title: `Layout ${i}`, mime: 'audio/wav' }) });
        const form = new FormData();
        form.append('file', new Blob([new Uint8Array(wav)], { type: 'audio/wav' }), 'a.wav');
        form.append('duration_ms', '1000');
        await api.upload(`/recordings/${row.id}/chunk`, form);
        await apiJson(`/recordings/${row.id}/finish`, { method: 'POST', body: JSON.stringify({ duration_ms: 1000 }) });
      }
    }, WAV(16000));
    await page.evaluate(() => ensureModule('meetings').then(() => MeetingsKit.openRecordings()));
    await page.waitForFunction(() => document.querySelectorAll('#recordings-list .recording-row').length >= 5, null, { timeout: 15000 });
    await page.waitForTimeout(500);
    return page.evaluate(async () => {
      const log = [];
      const rect = Element.prototype.getBoundingClientRect;
      const style = window.getComputedStyle;
      const width = Object.getOwnPropertyDescriptor(HTMLCanvasElement.prototype, 'width');
      Element.prototype.getBoundingClientRect = function (...args) { log.push('read'); return rect.apply(this, args); };
      window.getComputedStyle = function (...args) { log.push('read'); return style.apply(this, args); };
      Object.defineProperty(HTMLCanvasElement.prototype, 'width', { ...width, set(v) { log.push('write'); width.set.call(this, v); } });
      try {
        await MeetingsKit.renderRecordings();
        await new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(() => setTimeout(done, 50))));
      } finally {
        Element.prototype.getBoundingClientRect = rect;
        window.getComputedStyle = style;
        Object.defineProperty(HTMLCanvasElement.prototype, 'width', width);
      }
      const painted = [...document.querySelectorAll('.recording-wave')].filter((c) => c.offsetParent).map((c) => c.width);
      // A read after a write makes the browser lay out again: one per pass is the floor.
      const forced = log.filter((op, i) => op === 'read' && log.slice(0, i).includes('write') && log[i - 1] === 'write').length;
      return { rows: document.querySelectorAll('#recordings-list .recording-row').length, painted, writes: log.filter((op) => op === 'write').length, forced };
    });
  },
  async libraryActivity(page) {
    // A few notes so Activity has rows, then the Activity chip at 1440 wide: how many columns its cards sit in.
    await page.evaluate(async () => {
      for (let i = 0; i < 8; i += 1) await apiJson('/entries', { method: 'POST', body: JSON.stringify({ content: `Activity row ${i} for the log.`, defer_filing: true }) });
    });
    await page.evaluate(() => switchTab('library'));
    await page.waitForSelector('.library-chip-activity', { timeout: 15000 });
    await page.click('.library-chip-activity');
    await page.waitForFunction(() => document.querySelectorAll('#library-grid .library-card').length >= 4, null, { timeout: 15000 });
    await page.waitForTimeout(400);
    return page.evaluate(() => {
      const grid = document.getElementById('library-grid');
      const cards = [...grid.querySelectorAll('.library-card')].filter((c) => c.offsetParent);
      return {
        cards: cards.length,
        lefts: [...new Set(cards.map((c) => Math.round(c.getBoundingClientRect().left)))],
        columnCount: getComputedStyle(grid).columnCount,
        columnWidth: getComputedStyle(grid).columnWidth,
      };
    });
  },
  async targets(page) {
    const live = await page.evaluate(() => ['tour-title', 'tour-text'].map((id) => Boolean(document.getElementById(id)?.closest('[aria-live]'))));
    if (process.env.VIEW === 'phone') {
      //: A chart needs two days with something on them: three notes, each a day further back, whichever scenario ran first.
      const ids = await page.evaluate(async () => {
        const made = [];
        for (let i = 0; i < 3; i += 1) made.push((await apiJson('/entries', { method: 'POST', body: JSON.stringify({ content: `Chart row ${i}.`, defer_filing: true }) })).id);
        return made;
      });
      const backdate = 'import sqlite3, sys\ndb = sqlite3.connect(sys.argv[1], timeout=10)\nfor n, one in enumerate(sys.argv[2:]):\n    db.execute("UPDATE entries SET created_at = datetime(created_at, ?) WHERE id = ?", (f"-{n} days", one))\ndb.commit()';
      require('child_process').execFileSync('python3', ['-c', backdate, require('path').join(process.env.SCRATCH, 'tessellate.db'), ...ids.map(String)]);
      await page.evaluate(() => openStatistics());
      //: Under a page of charts the buttons wait behind "Show each" (askChartEach): pressed, as a reader would.
      await page.waitForSelector('.ask-chart-each > summary', { timeout: 15000 });
      const each = await page.evaluate(() => [...document.querySelectorAll('.ask-chart-each > summary')].filter((s) => s.offsetParent).map((s) => Math.round(s.getBoundingClientRect().height)));
      for (const summary of await page.locator('.ask-chart-each > summary:visible').all()) await summary.click();
      await page.waitForSelector('.ask-chart-chip', { timeout: 15000 });
      await page.waitForTimeout(500);
      const chips = await page.evaluate(() => [...document.querySelectorAll('.ask-chart-chip')].filter((c) => c.offsetParent).map((c) => Math.round(c.getBoundingClientRect().height)));
      const marks = await page.evaluate(() => [...new Set([...document.querySelectorAll('.stats-chart .ask-chart-pt')].map((g) => getComputedStyle(g).pointerEvents))]);
      await page.keyboard.press('Escape');
      //: The verdict links to the list only when the list has a row, so the record names one place.
      await page.route('**/privacy/receipt', async (route) => {
        const receipt = await (await route.fetch()).json();
        receipt.destinations = [{ host: 'example.com', port: 443, scope: 'internet', purposes: ['web search'], count: 1 }];
        await route.fulfill({ json: receipt });
      });
      await page.evaluate(() => openSettingsModal('privacy'));
      await page.waitForSelector('#privacy-verdict .linklike', { timeout: 15000 });
      const links = await page.evaluate(() => [...document.querySelectorAll('#settings-modal .linklike')].filter((b) => b.offsetParent).map((b) => ({ text: b.textContent.trim().slice(0, 30), h: Math.round(b.getBoundingClientRect().height * 10) / 10 })));
      return { live, chips, marks, links, each };
    }
    await page.evaluate(() => ensureModule('chartMaker'));
    const host = await page.evaluateHandle(() => {
      const div = document.createElement('div');
      div.className = 'ask-chart lane-c-probe';
      document.body.prepend(div);
      drawAskChart(div, { kind: 'bar', title: 'Days', rows: Array.from({ length: 31 }, (_, i) => ({ label: `Day ${i + 1}`, value: i + 1 })) });
      return div;
    });
    await page.waitForTimeout(600);
    const geo = await host.evaluate((div) => ({
      widths: [...div.querySelectorAll('.ask-chart-pt')].map((g) => Math.round(g.getBoundingClientRect().width)),
      centres: [...div.querySelectorAll('.ask-chart-pt > :last-child')].map((m) => { const r = m.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }),
      labels: [...div.querySelectorAll('.ask-chart-pt')].map((g) => g.getAttribute('aria-label')),
      y: div.querySelector('.ask-chart-hit').getBoundingClientRect().top + 20,
    }));
    const [x3] = geo.centres[3];
    const [x4] = geo.centres[4];
    await page.mouse.move(x3 + (x4 - x3) * 0.4, geo.y);
    await page.waitForTimeout(150);
    const nearTip = await host.evaluate((div) => div.querySelector('.ask-chart-tip:not(.hidden)')?.textContent || '');
    return { live, widths: geo.widths, slot: x4 - x3, labels: geo.labels, nearTip };
  },

  //: L-documents-3255: lists of links whose addresses Live hides, jumped through: CodeMirror's own complaints, and
  //: the empty pixels under the last drawn line where the document goes on below it.
  async longLinks(page) {
    const warnings = [];
    page.on('console', (m) => { if (/Measure loop|Viewport failed/.test(m.text())) warnings.push(m.text()); });
    const errors = [];
    page.on('pageerror', (e) => errors.push(e.message));
    await page.evaluate(() => switchTab('documents'));
    await page.waitForTimeout(1500);
    const docs = [];
    for (const [rows, long] of [[760, 600], [115, 4000]]) {
      const content = Array.from({ length: rows }, (_, i) => `- [Source ${i}](https://example.org/a/${i}?q=${'abcdefghij'.repeat(long / 10)})`).join('\n');
      await page.evaluate(async (c) => {
        const d = await apiJson('/documents', { method: 'POST', body: JSON.stringify({ title: 'Sources', content: c }) });
        await loadDocuments(d.id);
      }, content);
      await page.waitForFunction((n) => typeof docCmView !== 'undefined' && docCmView?.state.doc.lines === n, rows, { timeout: 30000 });
      await page.waitForTimeout(1000);
      warnings.length = 0;
      const gaps = await page.evaluate(async () => {
        const view = docCmView;
        const box = view.scrollDOM;
        const out = [];
        for (const at of [0.1, 0.5, 0.9, 0.3, 0.7, 0.02, 0.6, 0.45]) {
          box.scrollTop = box.scrollHeight * at;
          await new Promise((r) => setTimeout(r, 250));
          const last = [...view.contentDOM.querySelectorAll('.cm-line')].pop().getBoundingClientRect();
          const ends = view.viewport.to >= view.state.doc.length;
          out.push(ends ? 0 : Math.round(Math.max(0, box.getBoundingClientRect().bottom - last.bottom)));
        }
        return out;
      });
      docs.push({ rows, long, gaps, warnings: [...warnings], live: await page.evaluate(() => docCmView.contentDOM.querySelectorAll('.cm-md-link').length) });
    }
    return { docs, errors };
  },

  //: L-documents-213 and 227: a 465,000-character, 8,500-line JavaScript file at 4x CPU. Long tasks
  //: per wheel step and per key, the slowest key event, and CodeMirror's measure loop warnings.
  async bigCodeFile(page) {
    const lines = [];
    for (let i = 0; lines.length < 8500; i += 1) {
      lines.push(`// Section ${i}: helpers for the ledger, rows ${i * 10} to ${i * 10 + 9}, kept as plain functions with no state of their own.`);
      lines.push(`function section${i}(rows, opts = { strict: true, limit: ${i % 50} }) {`);
      lines.push(`  const out = [];`);
      lines.push(`  for (let n = 0; n < rows.length; n += 1) {`);
      lines.push(`    if (rows[n] && (rows[n].kind === "item${i}" || opts.strict)) out.push({ at: n, value: rows[n].value * ${i} });`);
      lines.push(`    else if (typeof rows[n] === "string") out.push([rows[n].trim(), [n, ${i}], { tag: "s${i}" }]);`);
      lines.push(`  }`);
      lines.push(`  return out.filter((r) => Array.isArray(r) ? r[1][0] > 0 : r.value > opts.limit);`);
      lines.push(`}`);
      lines.push(``);
    }
    const content = lines.slice(0, 8500).join('\n');
    const warnings = [];
    page.on('console', (m) => { if (/Measure loop|Viewport failed/.test(m.text())) warnings.push(m.text()); });
    await page.evaluate(() => switchTab('documents'));
    await page.waitForTimeout(2000);
    await page.evaluate(async (c) => {
      const d = await apiJson('/documents', { method: 'POST', body: JSON.stringify({ title: 'Big ledger', content: c, file_type: 'js' }) });
      await loadDocuments(d.id);
    }, content);
    await page.waitForSelector('.cm-editor.doc-content-code .cm-line', { timeout: 30000 });
    await page.waitForTimeout(3000);
    const cdp = await page.context().newCDPSession(page);
    const rate = Number(process.env.CPU_RATE || 4);
    await cdp.send('Emulation.setCPUThrottlingRate', { rate });
    await page.evaluate((r) => {
      window.lagThrottled = r;
      window.__lt = [];
      window.__ev = [];
      new PerformanceObserver((l) => l.getEntries().forEach((e) => window.__lt.push(Math.round(e.duration)))).observe({ type: 'longtask' });
      new PerformanceObserver((l) => l.getEntries().forEach((e) => window.__ev.push([e.name, Math.round(e.duration)]))).observe({ type: 'event', durationThreshold: 16 });
    }, rate);
    const take = () => page.evaluate(() => { const t = [window.__lt, window.__ev]; window.__lt = []; window.__ev = []; return t; });
    await page.waitForTimeout(1500);
    await take();
    const box = await page.evaluate(() => { const r = document.querySelector('.cm-editor.doc-content-code .cm-scroller').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; });
    await page.mouse.move(box[0], box[1]);
    const scroll = [];
    for (let i = 0; i < 10; i += 1) {
      await page.mouse.wheel(0, 900);
      await page.waitForTimeout(450);
      const [lt] = await take();
      scroll.push(lt.length ? Math.max(...lt) : 0);
    }
    await page.waitForTimeout(800);
    await take();
    await page.evaluate(() => { const v = docCmView; const line = v.state.doc.lineAt(v.viewport.from + 400); v.dispatch({ selection: { anchor: line.to } }); v.focus(); });
    await page.waitForTimeout(800);
    await take();
    const keys = [];
    const keyEvents = [];
    for (const ch of ' const probe = 12;') {
      await page.keyboard.type(ch);
      await page.waitForTimeout(250);
      const [lt, ev] = await take();
      keys.push(lt.length ? Math.max(...lt) : 0);
      keyEvents.push(...ev.filter(([n]) => /key|input|beforeinput/.test(n)).map(([, d]) => d));
    }
    await page.waitForTimeout(2500);
    const [after] = await take();
    await cdp.send('Emulation.setCPUThrottlingRate', { rate: 1 });
    //: L-documents-227: the code view's measure is watched, and a loop that kept restarting is a lag row naming its plugins.
    const measure = await page.evaluate(() => ({
      watched: docCmView?.measureWatched === true,
      rows: (window.LAG?.recent || []).filter((r) => r.kind === 'measure').map((r) => r.cause),
    }));
    return { rate, lines: content.split('\n').length, chars: content.length, scroll, keys, keyEvents, after, warnings, measure };
  },
};

(async () => {
  const fakeMic = ['--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream', '--autoplay-policy=no-user-gesture-required'];
  const sizes = { phone: { width: 390, height: 844 }, tablet: { width: 820, height: 1180 } };
  const phone = sizes[process.env.VIEW] ? { viewport: sizes[process.env.VIEW], hasTouch: true, isMobile: true } : { viewport: { width: 1440, height: 900 } };
  const { browser, ctx, page } = await boot({ ...phone, serviceWorkers: 'block', args: fakeMic });
  await ctx.grantPermissions(['microphone']);
  await page.waitForTimeout(1500);
  let out;
  try {
    out = await SCENARIOS[process.env.SCENARIO](page);
  } catch (error) {
    out = { error: String(error && error.stack || error).slice(0, 1500) };
  }
  console.log(JSON.stringify(out));
  await browser.close();
})();
