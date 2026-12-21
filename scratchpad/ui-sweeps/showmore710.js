// L-chat-710: Show more is on a note card only when the fold hides something. A 320-character note the
// list holds as a 300-character preview fits its clamp whole: no toggle, and the card shows all of it. A
// 2,400-character note keeps its toggle, and the click makes the body taller. Prints FAIL lines; none
// means it holds. Before the fix: the short note had a toggle and the click moved its height 91 px to 91 px.
const { boot } = require('./lib.js');
(async () => {
  const { browser, page } = await boot({});
  const words = (n) => Array.from({ length: n }, (_, i) => 'word' + (i % 9)).join(' ');
  const make = (text) => page.evaluate(async (t) => (await apiJson('/entries', { method: 'POST', body: JSON.stringify({ content: t }) })).id, text);
  const fits = await make('Fits710 ' + words(52));
  const long = await make('Long710 ' + words(400));
  await page.evaluate(() => { switchTab('notes'); window.showNotesSection && showNotesSection('browse'); });
  await page.waitForTimeout(700);
  await page.evaluate(() => loadEntries());
  await page.waitForSelector(`#entry-list li[data-id="${long}"]`, { timeout: 20000 }).catch(() => console.log('FAIL the seeded note never drew'));
  await page.waitForTimeout(1200);
  const read = (id) => page.evaluate((id) => {
    const li = document.querySelector(`#entry-list li[data-id="${id}"]`);
    const body = li.querySelector('.entry-content');
    return { toggle: Boolean(li.querySelector('.entry-more:not([hidden])')), height: body.clientHeight, scroll: body.scrollHeight, chars: body.textContent.length };
  }, id);
  const short = await read(fits);
  const before = await read(long);
  await page.click(`#entry-list li[data-id="${long}"] .entry-more`);
  await page.waitForTimeout(1200);
  const after = await read(long);
  console.log(JSON.stringify({ short, before, after }));
  if (short.toggle) console.log('FAIL a note that fits whole has a Show more toggle');
  if (short.chars < 319) console.log(`FAIL the short note shows ${short.chars} of its 319 characters`);
  if (short.scroll > short.height + 2) console.log('FAIL the short note is clipped');
  if (!before.toggle) console.log('FAIL the long note lost its toggle');
  if (after.height <= before.height) console.log(`FAIL Show more changed nothing: ${before.height} px to ${after.height} px`);
  await page.evaluate(async (ids) => { for (const id of ids) await api(`/entries/${id}`, { method: 'DELETE' }); }, [fits, long]);
  await browser.close();
})();
