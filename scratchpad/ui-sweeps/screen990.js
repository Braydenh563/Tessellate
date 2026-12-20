// L-chat-990 end to end: a chat turn on the fake tool-calling model (scratchpad/fake_openai_server.py,
// FAKE_TOOLS=find_on_screen on :8791) drives the screen; measures the frame, the walk, Stop, the audit
// rows (Activity) and the Settings, Tools switch.
const { boot } = require('./lib.js');
const FAKE = process.env.FAKE || 'http://127.0.0.1:8791/v1';
(async () => {
  const { page, browser } = await boot({ viewport: { width: 1280, height: 860 } });
  const errors = [];
  page.on('pageerror', (e) => errors.push(String(e).slice(0, 160)));
  const out = {};
  await page.evaluate(async (base) => {
    await api('/models/provider', { method: 'POST', body: JSON.stringify({ provider: 'openai', base_url: base }) }).catch(() => null);
    await api('/models/chat-model', { method: 'POST', body: JSON.stringify({ name: 'fake-local-tools' }) }).catch(() => null);
  }, FAKE);
  await page.evaluate(async () => { for (const content of ['Dentist on Tuesday at 3pm. Bring the forms.', 'Graph ideas: group notes by tag.']) await api('/entries', { method: 'POST', body: JSON.stringify({ content }) }); });
  await page.evaluate(() => switchTab('chat'));
  await page.waitForTimeout(1500);
  await page.evaluate(() => { const t = document.getElementById('tools-toggle'); if (!t.checked) t.click(); });
  await page.waitForTimeout(3000);
  const watch = () => page.evaluate(() => {
    window.__seen = { frame: 0, bar: '', hashes: [] };
    new MutationObserver(() => {
      const f = document.querySelector('.drive-frame'), b = document.querySelector('.drive-bar');
      if (f) { const r = f.getBoundingClientRect(); window.__seen.frame = Math.max(window.__seen.frame, Math.round(r.width)); window.__seen.frameStyle = getComputedStyle(f).borderTopWidth + '/' + getComputedStyle(f).position; }
      if (b) window.__seen.bar = b.textContent;
      window.__seen.hashes.push(location.hash);
    }).observe(document.body, { childList: true, subtree: true, attributes: true });
  });
  const ask = async (text) => {
    await page.evaluate((t) => sendChatMessage(t, { useTools: true }), text);
  };
  await watch();
  await ask('show me where the graph view is on screen');
  await page.waitForTimeout(9000);
  out.chat = await page.evaluate(() => document.getElementById('chat-messages').innerText.slice(0, 300));
  out.walk = await page.evaluate(() => ({ seen: window.__seen, framesLeft: document.querySelectorAll('.drive-frame,.drive-bar').length, hash: location.hash }));
  out.audit = await page.evaluate(async () => (await apiJson('/audit?entity_type=screen&limit=10')));
  // Stop: a second walk, Escape pressed while it runs
  await page.evaluate(() => switchTab('chat'));
  await ask('show me where the graph view is on screen');
  await page.waitForSelector('.drive-bar', { timeout: 15000 }).catch(() => null);
  out.barUp = await page.evaluate(() => !!document.querySelector('.drive-bar'));
  await page.keyboard.press('Escape');
  await page.waitForTimeout(800);
  out.afterEscape = await page.evaluate(() => document.querySelectorAll('.drive-frame,.drive-bar').length);
  await page.waitForTimeout(1500);
  out.audit2 = await page.evaluate(async () => (await apiJson('/audit?entity_type=screen&limit=10')).map?.((r) => r.summary || r.detail || JSON.stringify(r).slice(0, 80)));
  // Settings, Tools: switch it off, and the next turn must not drive
  const off = await page.evaluate(async () => { await api('/preferences', { method: 'PUT', body: JSON.stringify({ disabled_tools: ['find_on_screen'] }) }).catch(async () => api('/preferences', { method: 'PATCH', body: JSON.stringify({ disabled_tools: ['find_on_screen'] }) })); return (await apiJson('/preferences')).disabled_tools; });
  out.disabled = off;
  await page.evaluate(() => switchTab('chat'));
  const before = out.audit2?.length;
  await ask('show me where the reminders are on screen');
  await page.waitForTimeout(6000);
  out.afterOff = { frames: await page.evaluate(() => document.querySelectorAll('.drive-bar').length), rows: (await page.evaluate(async () => (await apiJson('/audit?entity_type=screen&limit=50')).length)), before };
  out.errors = errors;
  console.log(JSON.stringify(out, null, 1).slice(0, 3500));
  await browser.close();
})();
