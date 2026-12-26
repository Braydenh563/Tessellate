// Driver for tests/test_followups_own_notes_1213.py: the Ask box's Next strip and the inline "Try" button, no model.
const { boot } = require(process.env.SWEEPS + '/lib.js');
(async () => {
  const { page, browser } = await boot({});
  await page.waitForTimeout(2000);
  await page.evaluate(async () => {
    for (const [c, t] of [['Lecture on agents for week 5', ['uni']], ['Exam timetable: databases on 12 January', ['uni']], ['Starter fed with rye flour', ['baking']]]) {
      await apiJson('/entries', { method: 'POST', body: JSON.stringify({ content: c, tags: t }) });
    }
  });
  await page.evaluate(() => switchTab('notes'));
  await page.waitForTimeout(600);
  await page.evaluate(() => showNotesSection('ask'));
  await page.waitForTimeout(600);
  const read = () => page.evaluate(() => ({
    chips: [...document.querySelectorAll('#ask-followups .chip-interactive')].map((c) => ({ text: c.textContent, tab: c.tabIndex })),
    inline: [...document.querySelectorAll('#ai-answer button.answer-ask')].map((b) => b.textContent),
    answer: document.getElementById('ai-answer').textContent,
  }));
  const out = {};
  for (const q of ['what can u do?', 'hi']) {
    await page.fill('#question', q);
    await page.press('#question', 'Enter');
    await page.waitForFunction(() => !document.getElementById('ask-followups').classList.contains('hidden'), null, { timeout: 20000 }).catch(() => null);
    await page.waitForTimeout(800);
    out[q] = await read();
    if (q === 'what can u do?' && out[q].inline.length) {
      await page.click('#ai-answer button.answer-ask');
      await page.waitForTimeout(4000);
      out.clicked = await page.evaluate(() => [document.getElementById('question').value, document.getElementById('ai-answer').textContent.slice(0, 200)]);
    }
  }
  await browser.close();
  console.log(JSON.stringify(out));
})();
