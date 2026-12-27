// live.js: one browser kept open, so a look costs a second and not fifteen. Start it once (setsid node live.js > log &), then
//   k <width>[x<height>] [reload|css] [doc:<title>|tab:<name>] [js:<expression>|file.js] [press:<selector>] [key:<chord>] [type:<words>] [wait:<ms>] [out:<name>]
// Words run in order; each expression's value is printed; `out` writes $SCRATCH/shots/<name>-<width>.png.
const http = require('http'), fs = require('fs'), { open } = require('./h.js');
const pages = {};
const at = async (size) => {
  if (pages[size]) return pages[size];
  const [w, h] = size.split('x').map(Number);
  const { p } = await open({ vp: { width: w, height: h || (w < 600 ? 844 : w < 1000 ? 1180 : w < 1500 ? 768 : 1080) }, phone: w < 600 || h < 500 });
  await p.evaluate(() => [...document.querySelectorAll('button')].find((x) => x.textContent.trim() === 'Skip' && x.checkVisibility())?.click());
  return (pages[size] = p);
};
const steps = {
  reload: async (p) => { await p.reload({ waitUntil: 'domcontentloaded' }); await p.waitForTimeout(2200); await steps.css(p); },
  css: (p) => p.evaluate(async () => { const l = [...document.querySelectorAll('link[rel=stylesheet]')].find((x) => /blend\.css/.test(x.href)); const n = l.cloneNode(); n.href = '/css/blend.css?n=' + Date.now(); await new Promise((r) => { n.onload = r; l.after(n); }); l.remove(); }),
  doc: async (p, name) => { await p.evaluate(async (n) => { const all = await apiJson('/documents'); const d = (all.documents || all).find((x) => x.title === n); await openDocumentFromNote(d.id); }, name); await p.waitForFunction(() => typeof setDocView === 'function' && blend.doc, null, { timeout: 15000 }); await p.waitForTimeout(1200); },
  tab: async (p, name) => { await p.evaluate((n) => switchTab(n), name); await p.waitForTimeout(1200); },
  js: async (p, x) => { const v = await p.evaluate(/^[\w./-]+\.js$/.test(x) ? fs.readFileSync(x, 'utf8') : x); await p.waitForTimeout(250); return v; },
  press: async (p, s) => { await p.locator(s).first().click({ timeout: 3000 }); await p.waitForTimeout(450); },
  tap: async (p, s) => { await p.locator(s).first().tap({ timeout: 3000 }); await p.waitForTimeout(450); },
  hover: async (p, s) => { await p.locator(s).first().hover({ timeout: 3000 }); await p.waitForTimeout(300); },
  key: async (p, k) => { await p.keyboard.press(k); await p.waitForTimeout(250); },
  type: (p, t) => p.keyboard.type(t),
  wait: (p, ms) => p.waitForTimeout(+ms),
  size: async (p, s) => { const [width, height] = s.split('x').map(Number); await p.setViewportSize({ width, height }); await p.waitForTimeout(500); },
  out: (p, name, size) => p.screenshot({ path: `${process.env.SCRATCH}/shots/${name}-${size}.png` }),
};
http.createServer(async (q, s) => {
  let b = ''; for await (const c of q) b += c;
  const { size, words } = JSON.parse(b || "{}"), said = [];
  try {
    const p = await at(size); p.errs.length = 0;
    for (const w of words) { const i = w.indexOf(':'), k = i < 0 ? w : w.slice(0, i); const v = await steps[k](p, i < 0 ? '' : w.slice(i + 1), size); if (v !== undefined && v !== null && k === 'js') said.push(typeof v === 'string' ? v : JSON.stringify(v)); }
    if (p.errs.length) said.push('ERR ' + p.errs.join(' | '));
  } catch (e) { said.push('FAIL ' + e.message.slice(0, 700)); }
  s.end(said.join('\n') + '\n');
}).listen(9333, '127.0.0.1');
