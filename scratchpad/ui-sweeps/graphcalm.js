// How calm the Force map is at rest: names, leaders, name ink, crossings and how much of the free
// canvas the cloud fills. The owner has said twice that a map naming every dot is too busy (0.3.31,
// 2026-12-22); tests/test_graph_calm_1222.py holds the rule, this holds the numbers.
//
//   BASE=http://127.0.0.1:8802 SIZES=1280x740,1920x1080,390x844 THEMES=light,dark \
//     node scratchpad/ui-sweeps/graphcalm.js
//
// SHOTS=<dir> TAG=<name> also saves a picture of each case.
const { boot } = require('./lib.js');

const SIZES = (process.env.SIZES || '1280x740,1920x1080,390x844').split(',').map((s) => s.split('x').map(Number));
const THEMES = (process.env.THEMES || 'light,dark').split(',');

function measure() {
  const { gcTab: s = window.gcTab, gcLineGrid, gcCurvedLinks, gcBoxLineCount, gcFitInsets } = { ...window.GraphCanvasKit };
  const { k, x: tx, y: ty } = s.transform;
  const W = s.dims.w, H = s.dims.h;
  const boxes = (s.labelBoxes || []).map((b) => ({ id: b.id, lead: b.lead, l: b.left * k + tx, r: b.right * k + tx, t: b.top * k + ty, b: b.bottom * k + ty }));
  const dots = s.nodes.filter((n) => Number.isFinite(n.x)).map((n) => ({ id: n.id, x: n.x * k + tx, y: n.y * k + ty, r: (n.r || 6) * (s.dotScale || 1) * k, n }));
  const grid = gcLineGrid(s, gcCurvedLinks(s));
  let onLink = 0, onDot = 0, far = 0, area = 0, lead = 0, leadLongest = 0;
  for (const b of s.labelBoxes || []) if (gcBoxLineCount(grid, b)) onLink += 1;
  for (const b of boxes) {
    area += (b.r - b.l) * (b.b - b.t);
    const gap = (d) => Math.hypot(Math.max(b.l - d.x, 0, d.x - b.r), Math.max(b.t - d.y, 0, d.y - b.b));
    if (dots.some((d) => d.id !== b.id && gap(d) < d.r)) onDot += 1;
    const own = dots.find((d) => d.id === b.id);
    if (own && gap(own) - own.r > 14) far += 1;
    if (b.lead) { lead += 1; leadLongest = Math.max(leadLongest, Math.hypot(b.lead[2] - b.lead[0], b.lead[3] - b.lead[1]) * k); }
  }
  const inset = gcFitInsets(s);
  const free = { l: inset.left, t: inset.top, w: W - inset.left - inset.right, h: H - inset.top - inset.bottom };
  const xs = dots.flatMap((d) => [d.x - d.r, d.x + d.r]), ys = dots.flatMap((d) => [d.y - d.r, d.y + d.r]);
  const cw = Math.max(...xs) - Math.min(...xs), ch = Math.max(...ys) - Math.min(...ys);
  const pct = (v) => Math.round(v * 1000) / 10;
  const lone = dots.filter((d) => !(s.adj.get(d.id) || { size: 0 }).size);
  // An unlinked note is "between" when a linked note of another category is its nearest dot.
  const between = lone.filter((d) => {
    const near = dots.filter((o) => o !== d).sort((a, b) => Math.hypot(a.x - d.x, a.y - d.y) - Math.hypot(b.x - d.x, b.y - d.y))[0];
    return near && near.n.category !== d.n.category && !lone.includes(near);
  }).length;
  const legend = document.querySelector('#graph-card .graph-legend-row').getBoundingClientRect();
  let minGap = Infinity;
  for (let i = 0; i < dots.length; i++) for (let j = i + 1; j < dots.length; j++) minGap = Math.min(minGap, Math.hypot(dots[i].x - dots[j].x, dots[i].y - dots[j].y) - dots[i].r - dots[j].r);
  return {
    notes: dots.length, k: Math.round(k * 100) / 100, canvas: `${W}x${H}`, names: boxes.length, leaders: lead, leadLongest: Math.round(leadLongest),
    ink: pct(area / (W * H)), onLink, onDot, far, wide: pct(cw / free.w), tall: pct(ch / free.h), fill: pct((cw * ch) / (free.w * free.h)),
    lone: lone.length, between, minGap: Math.round(minGap), legend: `${Math.round(legend.width)}x${Math.round(legend.height)}`,
  };
}

(async () => {
  const fails = [];
  const jobs = SIZES.flatMap((size) => THEMES.map((theme) => ({ size, theme })));
  for (const { size: [width, height], theme } of jobs) {
    const phone = width < 600;
    process.env.THEME = theme;
    const { browser, page } = await boot({ viewport: { width, height }, ...(phone ? { isMobile: true, hasTouch: true } : {}), ...(process.env.SHOTS ? { scale: 2 } : {}) });
    await page.evaluate(() => switchTab('graph'));
    await page.mouse.move(2, 2);
    await page.waitForFunction(() => window.gcTab?.nodes?.length && !gcTab.layoutRunning, null, { timeout: 30000 }).catch(() => {});
    await page.waitForTimeout(Number(process.env.SETTLE) || 4000);
    const row = await page.evaluate(measure);
    console.log(`${width}x${height} ${theme} ${JSON.stringify(row)}`);
    if (row.leaders) fails.push(`${width} ${theme}: ${row.leaders} leaders at rest`);
    //: A crowded phone may stand a few names on plates over dots (the owner's call, L-graph-68).
    if (row.onDot > (width < 600 ? 5 : 0)) fails.push(`${width} ${theme}: ${row.onDot} names on a dot`);
    if (row.notes > 20 && row.names > row.notes * 0.4) fails.push(`${width} ${theme}: ${row.names} of ${row.notes} named at rest`);
    if (process.env.SHOTS) await page.screenshot({ path: `${process.env.SHOTS}/${process.env.TAG || 'calm'}-${row.notes}-${width}-${theme}.png` });
    await browser.close();
  }
  console.log(fails.length ? `FAIL  ${fails.join('; ')}` : 'PASS  calm at rest');
  process.exit(fails.length ? 1 : 0);
})().catch((e) => { console.log('ERR ' + e.stack); process.exit(1); });
