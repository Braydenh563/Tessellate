// The Notes rail's note text and connections land in one frame (L-general-5701's column).
const { boot } = require(process.env.SWEEPS + '/lib.js');
(async () => {
  const { browser, page } = await boot({ viewport: { width: 2560, height: 1300 } });
  await page.evaluate(async () => {
    const long = Array.from({ length: 40 }, (_, i) => `Line ${i} of a long note with plenty of words in it.`).join('\n\n');
    for (let i = 0; i < 6; i++) await apiJson('/entries', { method: 'POST', body: JSON.stringify({ content: `Note ${i} title\n\n${i % 2 ? long : 'short'}` }) });
  });
  await page.reload();
  await page.waitForFunction(() => document.querySelectorAll('#entry-list > li[data-id]').length >= 6);
  //: Every frame: where the connections start under the head, and how many are drawn.
  await page.evaluate(() => {
    window.__seen = [];
    const frame = () => {
      const body = document.getElementById('notes-rail-body');
      const rail = document.getElementById('notes-rail');
      if (rail && !rail.hidden && body && body.childElementCount) {
        const seen = `${body.dataset.key}|${Math.round(body.getBoundingClientRect().top)}`;
        if (__seen.at(-1) !== seen) __seen.push(seen);
      }
      requestAnimationFrame(frame);
    };
    requestAnimationFrame(frame);
    switchTab('notes');
  });
  const drawn = async () => {
    await page.waitForTimeout(1500);
    return page.evaluate(() => __seen.splice(0));
  };
  const out = [await drawn()];
  for (const n of [1, 2, 3, 4]) {
    await page.locator('#entry-list > li[data-id]').nth(n).focus();
    out.push(await drawn());
  }
  console.log(JSON.stringify(out));
  await browser.close();
})().catch((error) => { console.error(error); process.exit(1); });
