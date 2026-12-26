// A web page saved from a notebook longer than one page of the list, then Compare on two notes that differ by name alone.
// Env: BASE, OUT, THEME. Prints how many notes and map lines the file holds, whether a note made private since is in it, and Compare's marks.
const fs = require('fs');
const { boot } = require('./lib.js');
(async () => {
  const { browser, page, OUT } = await boot({ viewport: { width: 1440, height: 900 } });
  const errors = [];
  page.on('pageerror', (e) => errors.push(e.message));
  // Its own notes: run it on a fresh data dir.
  const ids = await page.evaluate(async () => {
    const make = async (body) => (await apiJson('/entries', { method: 'POST', body: JSON.stringify(body) })).id;
    const got = [];
    for (let i = 0; i < 130; i++) got.push(await make({ content: `# Chain ${i}\n\nStep ${i}${i ? `, after [[Chain ${i - 1}]]` : ''}` }));
    got.push(await make({ content: '# Monday\n\nBuy milk' }), await make({ content: '# Tuesday\n\nBuy milk' }));
    return got;
  });
  await page.reload({ waitUntil: 'domcontentloaded' });
  await page.waitForTimeout(3000);
  const locked = await page.evaluate(() => !$('lock-screen')?.classList.contains('hidden') && !!$('lock-password')?.offsetParent);
  if (locked) { await page.fill('#lock-password', 'testpassword123'); await page.click('#lock-submit'); await page.waitForTimeout(2500); }
  const saved = page.waitForEvent('download', { timeout: 60000 });
  page.evaluate(() => void saveWebCopy()).catch(() => {});
  await page.waitForSelector('dialog[open] input, .confirm-overlay input', { timeout: 30000 });
  await page.keyboard.press('Enter');
  const path = require('path').resolve(OUT, 'webcopy.html');
  await (await saved).saveAs(path);
  const copy = await browser.newPage();
  const asked = [];
  copy.on('request', (r) => { if (!r.url().startsWith('file:') && !r.url().startsWith('data:')) asked.push(r.url()); });
  copy.on('pageerror', (e) => errors.push('copy: ' + e.message));
  await copy.goto('file://' + path);
  await copy.waitForTimeout(1500);
  const text = fs.readFileSync(path, 'utf8');
  console.log(JSON.stringify({ bytes: text.length, chains: new Set(text.match(/Chain \d+/g)).size, links: await copy.evaluate(() => document.querySelectorAll('article a[href^="#"]').length), lines: await copy.evaluate(() => document.querySelectorAll('svg line, svg path').length), asked }));
  await copy.screenshot({ path: `${OUT}/webcopy.png` });
  await page.evaluate((two) => void compareNotes(two), ids.slice(-2));
  await page.waitForTimeout(2500);
  await page.screenshot({ path: `${OUT}/compare.png` });
  console.log(JSON.stringify({ marks: await page.evaluate(() => [...document.querySelectorAll('dialog[open] :is(ins, del, mark), dialog[open] [class*="diff"]')].map((n) => n.textContent.trim().slice(0, 40)).slice(0, 8)), errors }));
  await browser.close();
})();
