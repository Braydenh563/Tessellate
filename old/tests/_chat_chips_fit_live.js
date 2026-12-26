// Driver for tests/test_chat_chips_fit_l446.py: the Chat empty state's starters against the pane and the dock, no model, phone sizes.
const { boot } = require(process.env.SWEEPS + '/lib.js');
(async () => {
  const out = [];
  for (const [width, height] of [[390, 844], [390, 780], [375, 812], [412, 915], [393, 852]]) {
    const { page, browser } = await boot({ viewport: { width, height }, isMobile: true, hasTouch: true });
    await page.evaluate(async () => {
      for (const t of ['Gym plan\n\nPush day', 'Groceries\n\nMilk eggs', 'Trip\n\nBook flights']) {
        await apiJson('/entries', { method: 'POST', body: JSON.stringify({ content: t, category: 'Notes' }) });
      }
    });
    await page.goto(process.env.BASE + '/#chat', { waitUntil: 'domcontentloaded' });
    await page.waitForTimeout(2000);
    await page.evaluate(() => document.getElementById('tab-btn-chat').click());
    await page.waitForTimeout(2500);
    out.push({ width, height, ...(await page.evaluate(() => {
      const edge = document.getElementById('chat-messages').getBoundingClientRect().bottom;
      const dock = document.querySelector('#tab-chat .chat-dock').getBoundingClientRect().top;
      const shown = [...document.querySelectorAll('#chat-suggest > .chip-interactive')].filter((c) => c.getBoundingClientRect().height > 0);
      return { shown: shown.length, lowest: Math.max(0, ...shown.map((c) => Math.round(c.getBoundingClientRect().bottom))), edge: Math.round(edge), dock: Math.round(dock), offline: !document.getElementById('chat-offline').classList.contains('hidden') };
    })) });
    await browser.close();
  }
  console.log(JSON.stringify(out));
})();
