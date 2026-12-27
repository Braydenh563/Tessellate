// The measure behind tests/test_print_pages_1222.py: the print dialog, its preview and the paper, in the real app on a made-up
// document. Prints one JSON object and writes a PDF per case into OUT. Env: BASE, SWEEPS (scratchpad/ui-sweeps), OUT, THEME.
const { boot } = require(process.env.SWEEPS + '/lib.js');
const OUT = process.env.OUT;
const filler = (n) => `Paragraph ${n} says what the pages are for. ${'It carries on for a few lines so that a page fills and the next one starts. '.repeat(5)}`;
const TEXT = [
  '# Field guide', filler(1),
  '1. Pack the bag\n2. [x] Charge the lamp\n   and the spare one\n3. [ ] Find the map\n   in the blue drawer\n   - [ ] or the green one\n4. Leave early',
  ...Array.from({ length: 4 }, (_, i) => `## Part ${i + 1}\n\n${filler(10 + i)}\n\n${filler(20 + i)}\n\n### Detail ${i + 1}\n\n${filler(30 + i)}`),
  '| Item | Rating | Remark |\n| --- | --- | --- |\n' + Array.from({ length: 45 }, (_, i) => `| Thing ${i + 1} | high rating ${i + 1} | A remark that is long enough to take a second line in its narrow column, number ${i + 1} |`).join('\n'),
  '```mermaid\nflowchart LR\n  A[Start] --> B[Middle] --> C[End]\n```',
  '```js\nconst answer = 42;\n```', 'The last line of all.',
].join('\n\n');

//: The words a sheet shows: every character whose box is inside the page, hidden ones left out, clipped ones too.
const shown = () => {
  const over = (window.printTestSheet ||= new CSSStyleSheet());
  over.replaceSync('.print-paper { display: block !important; position: absolute; inset: 0 auto auto 0; }');
  if (!document.adoptedStyleSheets.includes(over)) document.adoptedStyleSheets = [...document.adoptedStyleSheets, over];
  const range = document.createRange();
  const pages = [...document.querySelectorAll('.print-paper > .print-page')].map((page) => {
    const box = page.getBoundingClientRect();
    const walk = document.createTreeWalker(page, NodeFilter.SHOW_TEXT);
    let out = '';
    while (walk.nextNode()) {
      const node = walk.currentNode;
      if (!node.data.trim() || getComputedStyle(node.parentElement).visibility !== 'visible') continue;
      const flow = node.parentElement.closest('.print-window')?.getBoundingClientRect() || box;
      //: What a diagram says in words is on the paper for a reader's software and clipped to nothing on the sheet.
      if (node.parentElement.closest('.visually-hidden')) {
        const at = node.parentElement.getBoundingClientRect();
        if (at.left >= flow.left - 2 && at.left < flow.right) out += node.data;
        continue;
      }
      for (let i = 0; i < node.data.length; i += 1) {
        range.setStart(node, i); range.setEnd(node, i + 1);
        const at = range.getClientRects()[0];
        if (at && at.width && at.left >= flow.left - 1 && at.right <= flow.right + 1 && at.top >= flow.top - 2 && at.bottom <= flow.bottom + 2) out += node.data[i];
      }
      out += ' ';
    }
    //: A list's number is the browser's own, no text of the page: it stands where its item's first line does.
    for (const item of page.querySelectorAll('ol:not(.print-contents ol) > li')) {
      if (!/decimal/.test(getComputedStyle(item).listStyleType)) continue;
      range.selectNodeContents(item);
      const flow = item.closest('.print-window').getBoundingClientRect();
      const at = range.getClientRects()[0];
      if (at && at.left >= flow.left - 1 && at.left < flow.right && at.top >= flow.top - 2 && at.top < flow.bottom) out += `${item.value || [...item.parentElement.children].indexOf(item) + (item.parentElement.start ?? 1)} `;
    }
    return out;
  });
  over.replaceSync('');
  return pages;
};

(async () => {
  const { browser, page } = await boot({ viewport: { width: 1440, height: 900 }, serviceWorkers: 'block' });
  const errors = [];
  page.on('pageerror', (error) => errors.push(error.message));
  const out = { theme: await page.evaluate(() => document.documentElement.dataset.theme), cases: {} };
  await page.evaluate(async (text) => {
    window.printed = 0;
    window.print = () => { window.printed += 1; };
    const made = await apiJson('/documents', { method: 'POST', body: JSON.stringify({ title: 'Field guide', content: text }) });
    switchTab('documents');
    await openDocument(made.id);
  }, TEXT);
  await page.waitForTimeout(700);
  await page.evaluate(() => ensureModule('printer'));

  const build = (setup) => page.evaluate(async (given) => {
    const setup = printPages.clean({ size: 'A4', ...given });
    const live = await docPaper(setup);
    window.job = printPages.build(live, setup, docPaper.facts());
    printPages.mount(window.job);
    return window.job.count;
  }, setup);
  const edges = () => page.evaluate(() => window.job && Array.from({ length: window.job.count }, (_, k) => {
    const sheet = window.job.page(k);
    return ['head', 'foot'].map((where) => [...sheet.querySelectorAll(`.print-${where} > *`)].map((slot) => slot.textContent));
  }));
  const pdf = async (name) => {
    out.cases[name] = { count: await page.evaluate(() => document.querySelectorAll('.print-paper > .print-page').length), pages: await page.evaluate(shown) };
    await page.pdf({ path: `${OUT}/${name}.pdf`, preferCSSPageSize: true, printBackground: true });
  };

  for (const [name, setup] of Object.entries({
    a4: {}, letterReport: { size: 'Letter', style: 'report', cover: true, contents: true, numberHeadings: true },
    a5Academic: { size: 'A5', style: 'academic', margin: 'narrow', textSize: 9 }, columns: { columns: '2', orientation: 'landscape' },
  })) {
    await build(setup);
    out.cases[name] = {};
    await pdf(name);
    //: What no page may do: end on a heading, or cut a row, a picture or a short block in two.
    Object.assign(out.cases[name], await page.evaluate(() => {
      const { blocks, stride, count } = window.job;
      const last = Array.from({ length: count }, (_, k) => blocks.filter((b) => b.from <= k && b.to >= k).at(-1)?.node);
      return {
        lonely: last.filter((node) => node?.matches('h1, h2, h3, h4, h5, h6')).map((node) => node.textContent),
        split: blocks.filter((b) => b.to > b.from && b.node.matches('figure, img, pre, .code-block, h1, h2, h3')).map((b) => b.node.className),
        stride,
      };
    }));
  }
  out.rowsCut = await page.evaluate(async () => {
    const live = await docPaper(printPages.clean({ size: 'A4' }));
    const job = printPages.build(live, printPages.clean({ size: 'A4' }), docPaper.facts());
    const names = Array.from({ length: job.count }, (_, k) => {
      const sheet = job.page(k);
      const host = document.body.appendChild(document.createElement('div'));
      host.style.cssText = 'position: fixed; inset: 0 auto auto 0;';
      host.append(sheet);
      const room = sheet.querySelector('.print-window').getBoundingClientRect();
      const rows = [...sheet.querySelectorAll('tbody tr')].filter((tr) => {
        const at = tr.getClientRects();
        return at.length && at[0].left >= room.left - 1 && at[0].left < room.right;
      });
      const seen = rows.map((tr) => [tr.cells[0].textContent, tr.getClientRects().length, tr.getBoundingClientRect().bottom <= room.bottom + 1]);
      const heads = [...sheet.querySelectorAll('.print-head-again, thead')].length;
      host.remove();
      return { seen, heads };
    });
    return names;
  });

  // The page's own look: ink, boxes, the task's second line, the name once.
  await build({ size: 'A4' });
  out.look = await page.evaluate(() => {
    const over = window.printTestSheet;
    over.replaceSync('.print-paper { display: block !important; position: absolute; inset: 0 auto auto 0; }');
    const first = document.querySelector('.print-paper > .print-page');
    const ink = (node) => getComputedStyle(node).color;
    const items = [...first.querySelectorAll('ol > li')];
    const range = document.createRange();
    const lefts = items.map((li) => {
      const box = li.querySelector(':scope .print-box');
      const words = li.querySelector('.print-task-words') || li;
      range.selectNodeContents(words);
      const lines = [...new Set([...range.getClientRects()].filter((r) => r.width > 8 && r.height < 40).map((r) => Math.round(r.top)))];
      return { box: box ? Math.round(box.getBoundingClientRect().left) : null, top: box ? Math.round(box.getBoundingClientRect().top) : null, first: Math.min(...lines), marker: getComputedStyle(li).listStyleType };
    });
    const look = {
      text: ink(first.querySelector('p')), page: getComputedStyle(first).backgroundColor,
      title: [...first.querySelectorAll('*')].filter((node) => !node.children.length && node.textContent.trim() === 'Field guide').length,
      items: lefts, inputs: first.querySelectorAll('input, button').length,
    };
    over.replaceSync('');
    return look;
  });

  // A drawing whose line ends are named by id: each sheet's copy names its own, and a board card that is all button stays.
  out.drawing = await page.evaluate(() => {
    const live = document.createElement('div');
    live.innerHTML = '<p>Before</p><svg width="100" height="40"><defs><marker id="tip" markerWidth="4" markerHeight="4"><path d="M0 0L4 2L0 4z"/></marker></defs><path d="M5 20H90" stroke="black" marker-end="url(#tip)"/></svg>'
      + '<button class="embed-card"><span>Another document</span></button>';
    const job = printPages.build(docExportClean.paper(live), printPages.clean({}), { title: 'x' });
    const svg = job.page(0).querySelector('svg');
    const ref = svg.querySelector('[marker-end]').getAttribute('marker-end').replace(/^url\(["']?#|["']?\)$/g, '');
    return { found: !!svg.querySelector(`#${CSS.escape(ref)}`), own: ref !== 'tip', card: job.page(0).textContent.includes('Another document') };
  });

  // Header, footer, first page, mirrored pages, number formats and own words, as the sheets carry them.
  out.edges = {};
  for (const [name, setup] of Object.entries({
    usual: {}, one: { numberFormat: '1' }, roman: { numberFormat: 'i' }, letters: { numberFormat: 'a' }, off: { numbers: false, firstPage: true, mirror: true },
    first: { firstPage: true }, mirror: { mirror: true, numberFormat: '1' }, words: { head: ['words', 'none', 'date'], words: 'Say "hello" <b>' },
  })) {
    await build(setup);
    out.edges[name] = await edges();
  }
  out.ranges = await page.evaluate(() => ['', '2-3', '3, 1', '4-', '9', 'x'].map((text) => printPages.pagesIn(text, 5)));
  await page.evaluate(() => printPages.unmount());

  // A code file prints as its listing, and a print the browser starts by itself prints the document too.
  out.listing = await page.evaluate(() => {
    window.dispatchEvent(new Event('beforeprint'));
    const pages = document.querySelectorAll('.print-paper > .print-page').length;
    window.dispatchEvent(new Event('afterprint'));
    return { pages, left: document.querySelectorAll('.print-paper').length };
  });
  await page.evaluate(async () => {
    const made = await apiJson('/documents', { method: 'POST', body: JSON.stringify({ title: 'add.py', content: Array.from({ length: 120 }, (_, i) => `value_${i} = ${i}`).join('\n') + '\n', file_type: 'py' }) });
    window.proseId = currentDoc.id;
    await openDocument(made.id);
  });
  await page.waitForTimeout(500);
  await build({ size: 'A4' });
  out.code = await page.evaluate(() => {
    const rows = [...document.querySelectorAll('.print-paper .doc-code-print-line')];
    return { rows: rows.length, first: [...rows[0].children].map((node) => node.textContent), last: [...rows.at(-1).children].map((node) => node.textContent), font: getComputedStyle(rows[0].lastElementChild).fontFamily,
      align: getComputedStyle(rows[0].firstElementChild).textAlign };
  });
  await page.evaluate(async () => {
    printPages.unmount();
    const made = await apiJson('/documents', { method: 'POST', body: JSON.stringify({ title: 'Tide chart', content: 'flowchart TD\n  A[Boat in] --> B{Tide high}\n  B -->|yes| C[Unload]\n', file_type: 'mmd' }) });
    await openDocument(made.id);
  });
  await page.waitForTimeout(500);
  await build({ size: 'A4' });
  out.diagram = await page.evaluate(() => {
    const picture = document.querySelector('.print-paper figure.md-mermaid :is(svg, img)');
    return { drawn: !!picture, words: document.querySelector('.print-paper').textContent, lines: document.querySelectorAll('.print-paper .doc-code-print-line').length };
  });
  await page.evaluate(async () => { printPages.unmount(); await openDocument(window.proseId); });
  await page.waitForTimeout(400);

  // The dialog.
  const open = async () => {
    await page.evaluate(() => { lazyScript('/js/documents-export.js').then(() => docExportHtmlRun.dialog('pdf')); });
    await page.waitForSelector('.doc-print-frame');
  };
  const pageOf = () => page.evaluate(() => {
    const sheet = document.querySelector('.doc-print-frame > .print-page');
    const at = sheet.getBoundingClientRect();
    const tray = document.querySelector('.doc-print-tray').getBoundingClientRect();
    return { size: ['w', 'h'].map((side) => sheet.style.getPropertyValue(`--print-${side}`)), ratio: at.height / at.width, words: sheet.textContent.replace(/\s+/g, ' ').trim().slice(0, 400), of: document.querySelector('.doc-print-nav [role=status]').textContent,
      fits: at.left >= tray.left && at.right <= tray.right && at.top >= tray.top && at.bottom <= tray.bottom };
  });
  await open();
  out.dialog = { first: await pageOf() };
  out.dialog.beside = await page.evaluate(() => {
    const [form, tray] = ['.doc-print-form', '.doc-print-preview'].map((name) => document.querySelector(name).getBoundingClientRect());
    return { beside: tray.left >= form.right, over: tray.top >= form.bottom - 1 };
  });
  out.dialog.checks = await page.evaluate(() => {
    document.getElementById('doc-print-more').click();
    return [...document.querySelectorAll('.doc-print-card label.setting-check')].filter((row) => row.offsetParent).map((row) => {
      const at = row.getBoundingClientRect();
      const box = row.querySelector('input').getBoundingClientRect();
      const words = row.querySelector('span').getBoundingClientRect();
      return { edge: Math.round(Math.min(box.left, words.left) - at.left), gap: Math.round(Math.max(box.left - words.right, words.left - box.right)) };
    });
  });
  await page.selectOption('.doc-print-form select[aria-label="Paper"]', 'A5');
  await page.waitForFunction(() => document.querySelector('.doc-print-frame > .print-page').style.getPropertyValue('--print-w') === '148mm');
  out.dialog.a5 = await pageOf();
  await page.click('.doc-print-nav [aria-label="Next page"]');
  out.dialog.second = await pageOf();
  //: Typing changes nothing until the field is left.
  await page.click('.doc-print-form [role=group][aria-label="Pages"] [data-value="range"]');
  await page.waitForTimeout(200);
  await page.evaluate(() => { window.drawnPages = document.querySelector('.doc-print-frame'); });
  await page.locator('#doc-print-range').pressSequentially('2-3');
  out.dialog.typing = await page.evaluate(() => window.drawnPages === document.querySelector('.doc-print-frame'));
  await page.locator('#doc-print-range').press('Tab');
  await page.waitForTimeout(150);
  out.dialog.range = (await pageOf()).of;
  const rows = () => page.evaluate(() => [...document.querySelectorAll('.doc-print-card .doc-print-label, .doc-print-card label.setting-check > span')].filter((node) => node.offsetParent).map((node) => node.firstChild.textContent));
  out.dialog.rows = {};
  for (const format of ['pdf', 'docx', 'html', 'md', 'txt']) {
    await page.selectOption('.doc-print-form select[aria-label="Format"]', format);
    await page.waitForTimeout(120);
    out.dialog.rows[format] = { rows: await rows(), preview: await page.evaluate(() => !!document.querySelector('.doc-print-preview').offsetParent), go: await page.textContent('#doc-print-go') };
  }
  await page.selectOption('.doc-print-form select[aria-label="Format"]', 'pdf');
  out.dialog.before = await page.evaluate(() => window.printed);
  await page.click('#doc-print-go');
  await page.waitForFunction(() => window.printed > 0);
  out.dialog.after = await page.evaluate(() => window.printed);
  out.dialog.printed = await page.evaluate(() => document.querySelectorAll('.print-paper > .print-page').length);
  await page.evaluate(() => window.dispatchEvent(new Event('afterprint')));
  out.dialog.gone = await page.evaluate(() => [document.querySelectorAll('.print-paper').length, document.body.classList.contains('printing-pages')]);
  out.dialog.kept = await page.evaluate(() => printPages.read().size);
  await open();
  out.dialog.again = (await pageOf()).size;
  await page.click('#doc-print-more');
  await page.click('#doc-print-reset');
  await page.click('.reset-card button.danger');
  await page.waitForTimeout(250);
  out.dialog.reset = (await pageOf()).size;
  await page.keyboard.press('Escape');

  // The desktop window, with a stand-in for its printer: what the dialog offers there and what each button asks for.
  const asked = [];
  let refuse = false;
  await page.route('**/desktop/print**', async (route) => {
    const request = route.request();
    if (request.method() === 'GET') return route.fulfill({ json: { available: true, printers: ['Study', 'Hall'], default: 'Hall' } });
    asked.push({ to: new URL(request.url()).pathname, body: request.postDataJSON(), sheets: await page.evaluate(() => document.querySelectorAll('.print-paper > .print-page').length) });
    if (refuse) return route.fulfill({ status: 409, json: { detail: 'Hall is not answering.' } });
    return route.fulfill({ json: request.url().endsWith('/pdf') ? { path: '/exports/Field.pdf', filename: 'Field.pdf', bytes: 9 } : { sent: request.postDataJSON().printer } });
  });
  await page.evaluate(() => { isDesktopShell = true; window.printed = 0; });
  const labels = () => page.evaluate(() => [...document.querySelectorAll('.doc-print-card .doc-print-label')].filter((node) => node.offsetParent).map((node) => node.textContent));
  const toastSays = (words) => page.waitForFunction((text) => document.body.innerText.includes(text), words);
  await open();
  await page.waitForSelector('#doc-print-save:not(.hidden)');
  out.desk = { rows: await labels(), quiet: asked.length };
  await page.selectOption('.doc-print-form select[aria-label="Printer"]', '');
  out.desk.windows = await labels();
  await page.selectOption('.doc-print-form select[aria-label="Printer"]', 'Study');
  await page.click('.doc-print-form [role=group][aria-label="Both sides"] [data-value="long"]');
  await page.click('#doc-print-go');
  await toastSays('Sent to Study.');
  await open();
  await page.waitForSelector('#doc-print-save:not(.hidden)');
  await page.click('#doc-print-save');
  await toastSays('Saved to /exports/Field.pdf');
  refuse = true;
  await open();
  await page.waitForSelector('#doc-print-save:not(.hidden)');
  await page.click('#doc-print-go');
  await toastSays('Hall is not answering.');
  Object.assign(out.desk, { asked, browser: await page.evaluate(() => window.printed), left: await page.evaluate(() => document.querySelectorAll('.print-paper').length) });
  await page.evaluate(() => { isDesktopShell = false; });

  // The manual, by the same dialog.
  await page.evaluate(() => lazyScript('/js/manual.js').then(() => openManual()));
  await page.click('[aria-label="Print the manual"]');
  await page.waitForSelector('.doc-print-frame');
  out.manualRows = await rows();
  await page.keyboard.press('Escape');
  out.manualStays = await page.evaluate(() => [!!document.querySelector('.doc-print-card'), !!document.querySelector('.manual-card')]);
  await page.click('[aria-label="Print the manual"]');
  await page.waitForSelector('.doc-print-frame');
  await page.evaluate(() => { window.printed = 0; });
  await page.click('#doc-print-go');
  await page.waitForFunction(() => window.printed > 0);
  await pdf('manual');
  out.lastTopic = await page.evaluate(() => [...document.querySelectorAll('.manual-topics .manual-topic h4')].at(-1).textContent);
  out.errors = errors;
  await browser.close();
  console.log(JSON.stringify(out));
})().catch((error) => { console.error(error); process.exit(1); });
