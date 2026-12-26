// askbrowser58.js: 3 sweeps of one surface in one file (the scratchpad cap, tests/test_scratchpad_size.py).
// PART picks one: 1 (was askbrowser58.js), 2 (was askbrowser58.js PART=2), 3 (was askbrowser58.js PART=3). With no PART the first runs. Each part is the old file, unchanged.
const PART = process.env.PART || '1';
if (!['1', '2', '3'].includes(PART)) throw new Error('PART must be one of 1, 2, 3');


//: boot() no longer seeds notes, so each part seeds the courses and study notes its question asks about:
//: two tag threads (study, courses) of three notes each, which the answer offers as thread chips.
async function seedCourses(page) {
  await page.evaluate(async () => {
    const rows = [
      ['study', 'Study plan for the statistics course: two chapters a week, notes after each.'],
      ['study', 'Study group meets Thursdays to go over the course problem sets.'],
      ['study', 'Study tip from the course lecturer: summarise each lecture in five lines.'],
      ['courses', 'Courses I want to take next year: statistics, databases, a writing course.'],
      ['courses', 'The databases course starts in September and needs the study guide.'],
      ['courses', 'Course fees for the writing course are due before the term starts.'],
    ];
    for (const [tag, content] of rows) {
      await apiJson('/entries', { method: 'POST', body: JSON.stringify({ content, tags: [tag], category: 'General' }) });
    }
  });
}

if (PART === '1') {
// L-chat-58: the Ask tab as a smart browser. Slice 1 numbers: the thread chips, the filter, the "N of M" heading.
//   BASE=http://127.0.0.1:8795 PLAYWRIGHT_BROWSERS_PATH=/opt/pw-browsers node scratchpad/ui-sweeps/askbrowser58.js  (W=390, THEME=dark)
const { boot } = require('./lib.js');
(async () => {
  const { browser, page } = await boot({ viewport: { width: Number(process.env.W || 1440), height: 900 } });
  await seedCourses(page);
  await page.evaluate(() => { switchTab('notes'); showNotesSection('ask'); });
  await page.waitForTimeout(800);
  await page.evaluate((q) => askQuestion(q), process.env.Q || 'What have I saved about courses & study?').catch(() => {});
  await page.waitForTimeout(6000);
  const snap = () => page.evaluate(() => {
    const r = (el) => { if (!el) return null; const b = el.getBoundingClientRect(); return { x: Math.round(b.x), y: Math.round(b.y), w: Math.round(b.width), h: Math.round(b.height) }; };
    const row = document.getElementById('ask-threads');
    const cards = [...document.querySelectorAll('#raw-results > li[data-id]')];
    return {
      row: r(row), rowOverflowX: row ? row.scrollWidth - row.clientWidth : null,
      chips: [...row.querySelectorAll('.chip')].map((c) => ({ t: c.textContent, pressed: c.getAttribute('aria-pressed'), ...r(c) })),
      cards: cards.length, visible: cards.filter((li) => li.getBoundingClientRect().height > 0).length,
      shown: document.getElementById('ask-records-shown')?.textContent, shownVisible: !document.getElementById('ask-records-shown')?.classList.contains('hidden'),
      fold: document.getElementById('ask-records-count')?.textContent,
      docOverflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
    };
  });
  console.log('before', JSON.stringify(await snap()));
  await page.locator('#ask-threads .chip').first().click();
  console.log('press1', JSON.stringify(await snap()));
  await page.locator('#ask-threads .chip').first().click();
  console.log('press2', JSON.stringify(await snap()));
  await browser.close();
})();
}

if (PART === '2') {
// L-chat-58 slice 2: Around this note. Opens the first card's neighbourhood and measures it.
//   BASE=http://127.0.0.1:8795 PLAYWRIGHT_BROWSERS_PATH=/opt/pw-browsers node scratchpad/ui-sweeps/askbrowser58.js PART=2  (W=390, THEME=dark)
const { boot } = require('./lib.js');
(async () => {
  const { browser, page } = await boot({ viewport: { width: Number(process.env.W || 1440), height: 900 } });
  await seedCourses(page);
  await page.evaluate(() => { switchTab('notes'); showNotesSection('ask'); });
  await page.waitForTimeout(800);
  await page.evaluate((q) => askQuestion(q), process.env.Q || 'What have I saved about courses & study?').catch(() => {});
  await page.waitForTimeout(6000);
  if (Number(process.env.W || 1440) < 600) await page.locator('#ask-records-fold').click();
  const btn = page.locator('#raw-results > li[data-id] .record-around').first();
  const before = await page.evaluate(() => ({ cards: document.querySelectorAll('#raw-results > li[data-id]').length, answer: document.getElementById('ai-answer').textContent.length }));
  const t0 = Date.now();
  await btn.click();
  await page.waitForSelector('.ask-around .connection-row, .ask-around .ask-around-note:not(:only-child)', { timeout: 8000 }).catch(() => {});
  const ms = Date.now() - t0;
  console.log(JSON.stringify(await page.evaluate(([b, ms]) => {
    const r = (el) => { const x = el.getBoundingClientRect(); return { x: Math.round(x.x), y: Math.round(x.y), w: Math.round(x.width), h: Math.round(x.height) }; };
    const li = document.querySelector('#raw-results > li[data-id] .ask-around')?.closest('li');
    const box = li?.querySelector('.ask-around');
    return {
      ms, before: b,
      after: { cards: document.querySelectorAll('#raw-results > li[data-id]').length, answer: document.getElementById('ai-answer').textContent.length },
      card: li && r(li), box: box && r(box), indent: box && Math.round(box.getBoundingClientRect().x - li.getBoundingClientRect().x),
      rows: [...(box?.querySelectorAll('.connection-row') || [])].map((x) => ({ t: x.textContent.slice(0, 40), ...r(x) })),
      note: box?.textContent.slice(0, 60), insideCard: !!box && box.getBoundingClientRect().right <= li.getBoundingClientRect().right + 1,
      docOverflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
    };
  }, [before, ms])));
  await btn.click();
  console.log('closed', await page.evaluate(() => document.querySelectorAll('.ask-around').length));
  await browser.close();
})();
}

if (PART === '3') {
// L-chat-58 slice 3: the trail and Back. Thread chip, then Around this note, then the arrow and the browser's Back.
//   BASE=http://127.0.0.1:8795 PLAYWRIGHT_BROWSERS_PATH=/opt/pw-browsers node scratchpad/ui-sweeps/askbrowser58.js PART=3
const { boot } = require('./lib.js');
(async () => {
  const { browser, page } = await boot({ viewport: { width: Number(process.env.W || 1440), height: 900 } });
  await seedCourses(page);
  await page.evaluate(() => { switchTab('notes'); showNotesSection('ask'); });
  await page.waitForTimeout(800);
  await page.evaluate((q) => askQuestion(q), 'What have I saved about courses & study?').catch(() => {});
  await page.waitForTimeout(6000);
  const snap = (tag) => page.evaluate((tag) => {
    const nav = document.getElementById('ask-browse-trail');
    const b = nav.getBoundingClientRect();
    const visible = [...document.querySelectorAll('#raw-results > li[data-id]')].filter((li) => !li.classList.contains('hidden')).length;
    return { tag, trail: nav.classList.contains('hidden') ? null : [...nav.querySelectorAll('.doc-crumb')].map((c) => c.textContent).join(' > '),
      h: Math.round(b.height), w: Math.round(b.width), visible, open: document.querySelectorAll('.ask-around').length,
      depth: history.state && history.state.browse || 0, len: history.length, hash: location.hash,
      back: Math.round(document.getElementById('ask-browse-back').getBoundingClientRect().height), overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth };
  }, tag);
  await page.waitForTimeout(3500); // the quick-note bundle (router-overlays.js) preloads three seconds after boot
  console.log(JSON.stringify(await snap('start')));
  await page.locator('#ask-threads .chip').first().click();
  console.log(JSON.stringify(await snap('thread')));
  await page.locator('#raw-results > li[data-id]:not(.hidden) .record-around').first().click();
  await page.waitForTimeout(800);
  console.log(JSON.stringify(await snap('note')));
  await page.goBack(); await page.waitForTimeout(600);
  console.log(JSON.stringify(await snap('browser back 1')));
  await page.goBack(); await page.waitForTimeout(600);
  console.log(JSON.stringify(await snap('browser back 2')));
  await page.locator('#ask-threads .chip').first().click();
  await page.locator('#raw-results > li[data-id]:not(.hidden) .record-around').first().click();
  await page.waitForTimeout(800);
  await page.locator('#ask-browse-back').click(); await page.waitForTimeout(600);
  console.log(JSON.stringify(await snap('arrow 1')));
  await page.locator('#ask-browse-trail .doc-crumb').first().click(); await page.waitForTimeout(600);
  console.log(JSON.stringify(await snap('crumb Answer')));
  await browser.close();
})();
}
