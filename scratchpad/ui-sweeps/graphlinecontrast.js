// Usage: THEME=light|dark BASE=http://127.0.0.1:8783 node graphlinecontrast.js (the 40-note fixture).
// Peak WCAG contrast of each line's middle pixels and of each dot's pixels against the ground (L-graph-38).
const { boot } = require('./lib.js');
(async () => {
  const { browser, page } = await boot({});
  await page.evaluate(() => switchTab('graph'));
  await page.waitForTimeout(8000);
  await page.mouse.move(2, 2);
  await page.waitForTimeout(800);
  const r = await page.evaluate(() => {
    const s = gcTab, c = s.canvas, ctx = c.getContext('2d'), dpr = c.width / c.getBoundingClientRect().width;
    const img = ctx.getImageData(0, 0, c.width, c.height).data;
    let el = c, bg = 'rgba(0, 0, 0, 0)';
    while (el && /rgba\(0, 0, 0, 0\)|transparent/.test(bg)) { bg = getComputedStyle(el).backgroundColor; el = el.parentElement; }
    const B = bg.match(/[\d.]+/g).map(Number);
    const lum = (r, g, b) => { const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; }; return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b); };
    const Lb = lum(B[0], B[1], B[2]);
    const px = (x, y) => { const i = (Math.round(y) * c.width + Math.round(x)) * 4; const a = img[i + 3] / 255; return [img[i] * a + B[0] * (1 - a), img[i + 1] * a + B[1] * (1 - a), img[i + 2] * a + B[2] * (1 - a)]; };
    const cr = (p) => { const L = lum(...p); return (Math.max(L, Lb) + 0.05) / (Math.min(L, Lb) + 0.05); };
    const t = s.transform, k = t.k;
    const scr = (n) => [(n.x * k + t.x) * dpr, (n.y * k + t.y) * dpr];
    const dotR = (n) => (GraphCanvasKit.gcDotR ? GraphCanvasKit.gcDotR(n, s) : n.r);
    const lines = { same: [], cross: [] };
    for (const e of s.edges) {
      const [ax, ay] = scr(e.source), [bx, by] = scr(e.target);
      const len = Math.hypot(bx - ax, by - ay);
      if (len < (dotR(e.source) + dotR(e.target)) * k * dpr + 20) continue;
      let peak = 1, seen = 0;
      const nx = -(by - ay) / len, ny = (bx - ax) / len;
      for (let u = 0.3; u <= 0.7; u += 0.05) {
        const bow = GraphCanvasKit.gcCurvedLinks(s) ? GraphCanvasKit.gcBowPoint(e.source, e.target, null, e._side) : { x: (e.source.x + e.target.x) / 2, y: (e.source.y + e.target.y) / 2 };
        const [cx2, cy2] = scr(bow);
        const mx = (1 - u) ** 2 * ax + 2 * u * (1 - u) * cx2 + u * u * bx, my = (1 - u) ** 2 * ay + 2 * u * (1 - u) * cy2 + u * u * by;
        if (mx < 0 || my < 0 || mx >= c.width || my >= c.height) continue;
        if (s.nodes.some((n) => { const [x, y] = scr(n); return Math.hypot(x - mx, y - my) < dotR(n) * k * dpr + 4; })) continue;
        if ((s.labelBoxes || []).some((b) => { const X = mx / dpr, Y = my / dpr; return X >= b.left * k + t.x - 6 && X <= b.right * k + t.x + 6 && Y >= b.top * k + t.y - 6 && Y <= b.bottom * k + t.y + 6; })) continue;
        seen++;
        for (let d = -3 * dpr; d <= 3 * dpr; d += 0.5) peak = Math.max(peak, cr(px(mx + nx * d, my + ny * d)));
      }
      if (!seen) continue;
      (e._cross ? lines.cross : lines.same).push(peak);
    }
    const dots = {};
    for (const n of s.nodes) {
      const [x, y] = scr(n), R = dotR(n) * k * dpr;
      let peak = 1;
      for (let dx = -R; dx <= R; dx += 1) for (let dy = -R; dy <= R; dy += 1) if (dx * dx + dy * dy <= R * R) peak = Math.max(peak, cr(px(x + dx, y + dy)));
      dots[n.colour] = Math.min(dots[n.colour] ?? 99, peak);
    }
    const med = (a) => { a.sort((x, y) => x - y); return a.length ? +a[a.length >> 1].toFixed(2) : null; };
    const mn = (a) => (a.length ? +Math.min(...a).toFixed(2) : null);
    return { ink: GraphCanvasKit.s.gcTokens.ink, dpr, arrows: GraphCanvasKit.gcArrows(s), bg, curved: !!s.curved, same: { n: lines.same.length, med: med(lines.same), min: mn(lines.same) }, cross: { n: lines.cross.length, med: med(lines.cross), min: mn(lines.cross) }, dots: Object.fromEntries(Object.entries(dots).map(([k2, v]) => [k2, +v.toFixed(2)])) };
  });
  console.log(JSON.stringify(r));
  await browser.close();
  // Every line and every dot at 3:1 or more (WCAG 1.4.11).
  const worst = Math.min(r.same.min ?? 99, r.cross.min ?? 99, ...Object.values(r.dots));
  if (worst < 3) { console.log(`FAIL lowest ${worst}`); process.exit(1); }
})().catch((e) => { console.log('ERR ' + e.stack); process.exit(1); });
