// chatstage1122.js: 2 sweeps of one surface in one file (the scratchpad cap, tests/test_scratchpad_size.py).
// PART picks one: import (was chatstage1122.js), discard (was chatstage1122.js PART=discard). With no PART the first runs. Each part is the old file, unchanged.
const PART = process.env.PART || 'import';
if (!['import', 'discard'].includes(PART)) throw new Error('PART must be one of import, discard');

if (PART === 'import') {
// A .py chosen in the chat is staged, not imported, until send (the owner, 2026-11-22).
// Counts /documents/import and /media/upload requests and the documents list at each step.
const { boot, BASE } = require('./lib.js');
(async () => {
  const { browser, page } = await boot();
  const posts = [];
  page.on('request', (r) => { if (r.method() === 'POST' && /\/(documents\/import|media\/upload)/.test(r.url())) posts.push(r.url().replace(BASE, '')); });
  let chatBody = '';
  page.on('request', (r) => { if (r.method() === 'POST' && /\/chat/.test(r.url()) && r.postData()?.startsWith('{"question')) chatBody = r.postData(); });
  const docs = async () => (await page.evaluate(() => apiJson('/documents'))).length ?? -1;
  const file = { name: 'staged_demo.py', mimeType: 'text/x-python', buffer: Buffer.from('def hello():\n    return 1\n') };
  await page.evaluate(() => switchTab('chat'));
  await page.waitForTimeout(800);
  const before = await docs();
  await page.setInputFiles('#chat-image-input', file);
  await page.waitForTimeout(800);
  const chip = await page.$$eval('#chat-doc-attachments > *', (els) => els.map((e) => e.textContent.trim().slice(0, 40)));
  console.log('after attach: posts', posts.length, 'docs', (await docs()) - before, 'chips', JSON.stringify(chip));
  await page.click('#chat-doc-attachments [aria-label^="Don\'t send"], #chat-doc-attachments button[title^="Don\'t send"]');
  await page.waitForTimeout(400);
  console.log('after remove: posts', posts.length, 'docs', (await docs()) - before, 'chips', await page.$$eval('#chat-doc-attachments > *', (e) => e.length));
  await page.setInputFiles('#chat-image-input', file);
  await page.waitForTimeout(500);
  await page.fill('#chat-input', 'what does this file do');
  await page.keyboard.press('Enter');
  await page.waitForTimeout(4000);
  console.log('after send: posts', JSON.stringify(posts), 'docs', (await docs()) - before,
    'document_ids', JSON.stringify(JSON.parse(chatBody || '{}').document_ids), 'cards', await page.evaluate(() => [...document.querySelectorAll('#chat-messages .msg.user')].at(-1).previousElementSibling?.textContent.trim().slice(0, 60)));
  await browser.close();
})();
}

if (PART === 'discard') {
const { boot } = require('/home/user/tessellate/scratchpad/ui-sweeps/lib.js');
(async () => {
  const { browser, page } = await boot({ viewport: { width: 1440, height: 900 } });
  const posts = [];
  page.on('request', (r) => { if (r.method() !== 'GET' && /documents|attachments|media|import/.test(r.url())) posts.push(r.method() + ' ' + r.url()); });
  const docs = () => page.evaluate(async () => (await (await fetch('/documents', { headers: authHeaders ? authHeaders() : {} })).text()).length);
  const state = (tag) => page.evaluate((tag) => tag + ' staged=' + attachedDocuments.filter((d) => d.file).length + ' chips=' + document.querySelectorAll('#chat-doc-attachments .att-chip, #chat-documents-attached > *').length + ' input=' + JSON.stringify($('chat-input').value), tag);
  await page.evaluate(() => switchView ? switchView('chat') : null).catch(() => {});
  await page.evaluate(() => { $('chat-input'); });
  await page.waitForTimeout(800);
  const before = await docs().catch((e) => 'docs err ' + e.message);
  await page.evaluate(() => { $('chat-input').value = 'draft words'; importChatDocuments([new File(['print(1)\n'], 'probe.py', { type: 'text/x-python' })]); });
  await page.waitForTimeout(600); console.log(await state('staged'));
  await page.evaluate(() => newChatConversation());
  console.log(await state('after new chat'));
  await page.evaluate(() => importChatDocuments([new File(['x'], 'two.py', { type: 'text/x-python' })])); await page.waitForTimeout(300);
  console.log(await state('staged again'));
  const id = await page.evaluate(async () => { const r = await apiJson('/conversations', { method: 'POST', body: JSON.stringify({ question: 'probe', answer: 'ok' }) }).catch((e) => null); const l = await apiJson('/conversations').catch(() => []); const rows = l.conversations || l; return (r && r.id) || (rows[0] && rows[0].id) || null; });
  if (id) { await page.evaluate((id) => openConversation(id), id); await page.waitForTimeout(800); console.log(await state('after open conv ' + id)); } else console.log('no conversation to open');
  console.log('docs before/after', before, await docs().catch(() => 'err'), 'writes', posts.length, posts.join(' | '));
  await browser.close();
})();
}
