// L-chat-279: Library Skills cards with no model: Run disabled with the reason on the card, then a model back.
const { boot } = require('./lib.js');
(async () => {
  const { browser, page } = await boot({ viewport: { width: 1440, height: 900 } });
  await page.evaluate(() => switchTab('library')); await page.waitForTimeout(1000);
  await page.evaluate(() => document.querySelector('#library-subtabs [data-target="library-view-skills"]')?.click()); await page.waitForTimeout(1800);
  const read = () => page.evaluate(() => {
    const cards = [...document.querySelectorAll('.skill-card')].filter((c) => c.getClientRects().length);
    const run = (c) => c.querySelector('.skill-card-footer > button');
    const gate = (c) => c.querySelector('.skill-card-gate');
    return { cards: cards.length, disabled: cards.filter((c) => run(c).disabled).length, reasonShown: cards.filter((c) => gate(c).getClientRects().length).length, ai_off: aiIsOff(), h: Math.round(cards[0].getBoundingClientRect().height) };
  });
  console.log('model state', JSON.stringify(await read()));
  await page.evaluate(() => { modelStatus = { ...modelStatus, ai_off: true }; document.dispatchEvent(new CustomEvent('mm-model-gate', { detail: { off: true } })); });
  console.log('no model   ', JSON.stringify(await read()));
  await page.evaluate(() => { modelStatus = { ...modelStatus, ai_off: false }; document.dispatchEvent(new CustomEvent('mm-model-gate', { detail: { off: false } })); });
  console.log('model back ', JSON.stringify(await read()));
  await browser.close();
})();
