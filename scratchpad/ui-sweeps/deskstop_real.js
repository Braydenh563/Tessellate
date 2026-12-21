// L-documents-304: the writing desk's Stop on a real model; the model server's log must show the cancel.
// BASE app, MODEL_URL llama-server /v1, MODEL name. Prints the stream events seen and the cancel count.
const fs = require('fs');
const { boot } = require('./lib.js');
const LOG = process.env.LLAMA_LOG || '/tmp/memorymap-llama/server-8080.log';
const cancels = () => (fs.readFileSync(LOG, 'utf8').match(/stop: cancel task/g) || []).length;
(async () => {
  const { page, browser } = await boot({});
  await page.waitForTimeout(3000);
  const wired = await page.evaluate(async ({ base, model }) => {
    const p = await api('/models/provider', { method: 'POST', body: JSON.stringify({ provider: 'openai', base_url: base }) }).then((r) => r.json());
    const m = await api('/models/chat-model', { method: 'POST', body: JSON.stringify({ name: model }) }).then((r) => r.status);
    return { reachable: p.reachable, model: m };
  }, { base: process.env.MODEL_URL, model: process.env.MODEL });
  console.log('wired', JSON.stringify(wired));
  const before = cancels();
  const seen = await page.evaluate(async () => {
    const ctl = new AbortController();
    const kinds = [];
    const res = await api.stream('/drafts/compose/stream', { method: 'POST', signal: ctl.signal,
      body: JSON.stringify({ thoughts: 'A long letter to my team about the garden project, its budget, its volunteers and the plan for spring.', kind: 'draft', length: 'long' }) });
    const reader = res.body.getReader();
    const t0 = performance.now();
    let text = '';
    while (performance.now() - t0 < 240000) {
      const { value, done } = await reader.read();
      if (done) break;
      text += new TextDecoder().decode(value);
      const n = (text.match(/"type": ?"(token|delta|chunk)"/g) || []).length;
      if (n >= 3) { ctl.abort(); kinds.push('aborted after ' + n + ' tokens at ' + Math.round(performance.now() - t0) + ' ms'); break; }
    }
    kinds.push(text.slice(0, 160));
    return kinds;
  });
  console.log('seen', JSON.stringify(seen));
  await page.waitForTimeout(8000);
  console.log('cancels in the model log: before', before, 'after', cancels());
  await browser.close();
})();
