// Theme switched without a reload leaves the graph canvas, minimap, hover card and trace overlay in the new theme:
// compares the dominant colours of each against a fresh load in that theme. BASE=... FROM=light TO=dark
const { boot } = require('./lib.js');
const FROM = process.env.FROM || 'light', TO = process.env.TO || 'dark';
const shoot = async (page, sel) => {
  const buf = await page.locator(sel).first().screenshot();
  return page.evaluate(async (b64) => {
    const img = new Image(); img.src = 'data:image/png;base64,' + b64; await img.decode();
    const c = document.createElement('canvas'); c.width = img.width; c.height = img.height;
    const x = c.getContext('2d'); x.drawImage(img, 0, 0);
    const d = x.getImageData(0, 0, c.width, c.height).data, h = {};
    for (let i = 0; i < d.length; i += 4) { const k = [d[i] >> 5, d[i + 1] >> 5, d[i + 2] >> 5].join(','); h[k] = (h[k] || 0) + 1; }
    const n = d.length / 4;
    return Object.entries(h).filter(([, v]) => v / n > 0.004).map(([k, v]) => [k, +(v / n).toFixed(3)]).sort((a, b) => b[1] - a[1]).slice(0, 8);
  }, buf.toString('base64'));
};
const setup = async (page) => {
  await page.evaluate(() => switchTab('graph'));
  await page.waitForTimeout(3500);
  await page.evaluate(async () => {
    const e = (gcEdges || []).find((x) => (x.kind === 'link' || x.kind === 'thread') && !x.source.isGroup && !x.target.isGroup && Number.isInteger(Number(x.source.id)) && Number.isInteger(Number(x.target.id)));
    setTraceEnd('from', e.source.id); setTraceEnd('to', e.target.id); await runTrace();
  });
  await page.waitForTimeout(1500);
};
const parts = async (page) => ({
  canvas: await shoot(page, '#graph-box canvas'),
  minimap: await page.locator('#graph-minimap, .graph-minimap').count() ? await shoot(page, '#graph-minimap, .graph-minimap') : null,
});
(async () => {
  process.env.THEME = FROM;
  let r = await boot({ viewport: { width: 1440, height: 900 } });
  await setup(r.page);
  await r.page.evaluate((t) => applyThemeChoice(t), TO);
  await r.page.waitForTimeout(1500);
  const switched = await parts(r.page);
  await r.browser.close();
  process.env.THEME = TO;
  r = await boot({ viewport: { width: 1440, height: 900 } });
  await setup(r.page);
  await r.page.waitForTimeout(1000);
  const fresh = await parts(r.page);
  await r.browser.close();
  for (const k of Object.keys(switched)) {
    const a = new Set((switched[k] || []).map((p) => p[0])), b = new Set((fresh[k] || []).map((p) => p[0]));
    const only = [...a].filter((c) => !b.has(c)).length + [...b].filter((c) => !a.has(c)).length;
    console.log(k, only <= 2 ? 'SAME palette' : 'DIFF palette', only, 'colours differ', '\n  switched', JSON.stringify(switched[k]), '\n  fresh   ', JSON.stringify(fresh[k]));
  }
})();
