// **Every layout's fitted drawing is clear of everything over the map, on it, and centred** (L-graph-95; the owner,
// 2026-12-26: "tree graph gets cut off at the top when fitted ... some graphs clash with the zoom buttons").
// Each layout of the picker at 390, 1366, 1920 and 2560 wide, with the key open and folded (KEY=folded). What was
// painted is what is measured: every dot, and every name as `fillText` put it on the canvas, against what lies over it
// (`elementFromPoint`, so any bar, button or panel counts, listed or not) and against the map's edge.
// MISS: a dot or a name covered or cut; or the drawing's centre more than 2% off the free area's centre (`gcFitInsets`),
// for the layouts in CENTRED. A Timeline starts at its first row, an Arc's names all lean one way, a Tree on a phone
// opens on its first rows, and a scene stands beside its card: those print their margins only.
// BASE=..., LAYOUTS=..., VPS=390x844,... and SHOT=<folder> narrow or picture a run; exit 1 on any miss. Sizes run together.
const { boot } = require('./lib.js');
const LAYOUTS = (process.env.LAYOUTS || 'force,tree,timeline,radial,arc,map,treemap,tessellation,matrix,subway,galaxy,brain,islands,city,ocean,spiral').split(',');
const VPS = (process.env.VPS || '390x844,1366x768,1920x1080,2560x1440').split(',').map((v) => v.split('x').map(Number));
const CENTRED = new Set(['force', 'radial', 'map', 'treemap', 'tessellation', 'tree']);

//: Runs in the page: remembers each text painted, where it landed on its canvas.
function record() {
  const draw = CanvasRenderingContext2D.prototype.fillText;
  CanvasRenderingContext2D.prototype.fillText = function fillText(text, x, y, ...rest) {
    if (window.painted && this.globalAlpha > 0.05) {
      const m = this.measureText(text), t = this.getTransform();
      const [l, r, u, d] = [x - m.actualBoundingBoxLeft, x + m.actualBoundingBoxRight, y - m.actualBoundingBoxAscent, y + m.actualBoundingBoxDescent];
      const at = [[l, u], [r, u], [r, d], [l, d]].map(([a, b]) => [t.a * a + t.c * b + t.e, t.b * a + t.d * b + t.f]);
      const [xs, ys] = [at.map((p) => p[0]), at.map((p) => p[1])];
      window.painted.push({ text: String(text), on: this.canvas, l: Math.min(...xs), r: Math.max(...xs), u: Math.min(...ys), d: Math.max(...ys) });
    }
    return draw.call(this, text, x, y, ...rest);
  };
}

async function measure() {
  const s = gcTab, t = s.transform, map = s.canvas.getBoundingClientRect(), dpr = s.canvas.width / map.width;
  window.painted = [];
  gcRequestDraw(s);
  await new Promise((done) => setTimeout(done, 250));
  const names = new Map();
  for (const p of window.painted) if (p.on.width === s.canvas.width) names.set([p.text, Math.round(p.l), Math.round(p.u)].join(), { text: p.text, l: p.l / dpr, r: p.r / dpr, u: p.u / dpr, d: p.d / dpr });
  window.painted = null;
  const over = (b) => {
    if (b.l < -1 || b.u < -1 || b.r > map.width + 1 || b.d > map.height + 1) return 'the edge';
    for (const x of [b.l + 1, (b.l + b.r) / 2, b.r - 1]) for (const y of [b.u + 1, (b.u + b.d) / 2, b.d - 1]) {
      const el = document.elementFromPoint(map.left + x, map.top + y);
      if (el && el !== s.canvas && !el.contains(s.canvas) && !el.closest('#graph-svg')) return `#${(el.closest('[id]') || el).id}`;
    }
    return null;
  };
  //: A matrix's notes are its rows, and a scene draws its own dots: both are measured by their names.
  const flat = s.layoutKind !== 'matrix' && !s.tree?.solid;
  const dots = !flat ? [] : s.nodes.filter((n) => Number.isFinite(n.x)).map((n) => {
    const [x, y, r] = [t.applyX(n.x), t.applyY(n.y), Math.max(2, (n.r || 6) * t.k)];
    return { text: `dot ${(n.preview || '').slice(0, 20)}`, l: x - r, r: x + r, u: y - r, d: y + r };
  });
  const all = [...dots, ...names.values()];
  const hits = all.map((b) => [b.text, over(b)]).filter(([, what]) => what);
  const boxes = [...(s.tree?.treemap || []).map((c) => [c.x0, c.x1, c.y0, c.y1]), ...(s.topicPlates || []).map((p) => [p.left, p.right, p.top, p.bottom])];
  //: A Map of meaning's one muted line stands at the foot of the map, not in the drawing.
  if (s.tree?.map) {
    all.splice(dots.length, names.size);
    boxes.push(...(s.labelBoxes || []).map((p) => [p.left, p.right, p.top, p.bottom]));
  }
  for (const [l, r, u, d] of boxes) all.push({ l: t.applyX(l), r: t.applyX(r), u: t.applyY(u), d: t.applyY(d) });
  const box = { l: Math.min(...all.map((b) => b.l)), r: Math.max(...all.map((b) => b.r)), u: Math.min(...all.map((b) => b.u)), d: Math.max(...all.map((b) => b.d)) };
  const ins = gcFitInsets(s, false);
  const off = (lo, hi, a, b, size) => +((lo + hi - (a + size - b)) / 2 / (size - a - b)).toFixed(3);
  return {
    k: +t.k.toFixed(2), margins: [box.l, map.width - box.r, box.u, map.height - box.d].map(Math.round),
    cx: off(box.l, box.r, ins.left, ins.right, map.width), cy: off(box.u, box.d, ins.top, ins.bottom, map.height),
    part: Boolean(s.fitPart), names: names.size, hits: hits.length, first: hits.slice(0, 3),
  };
}

(async () => {
  let misses = 0;
  await Promise.all(VPS.map(async ([W, H]) => {
    const { browser, page } = await boot({ viewport: { width: W, height: H }, ...(W < 600 && { hasTouch: true, isMobile: true }) });
    await page.evaluate(record);
    await page.evaluate(() => switchTab('graph'));
    await page.waitForTimeout(2500);
    if (process.env.KEY === 'folded') await page.evaluate(() => document.getElementById('graph-legend-toggle').click());
    for (const layout of LAYOUTS) {
      await page.evaluate((to) => { const e = document.getElementById('graph-layout'); e.value = to; e.dispatchEvent(new Event('change', { bubbles: true })); }, layout);
      //: At rest: the same camera five looks running.
      for (let i = 0, same = 0, last = ''; i < 50 && same < 5; i += 1) {
        await page.waitForTimeout(200);
        const now = await page.evaluate(() => JSON.stringify([gcTab.layoutKind, gcTab.layoutRunning, gcTab.transform, gcTab.tree?.solid?.cam]));
        same = now === last && i > 5 ? same + 1 : 0;
        last = now;
      }
      const r = await page.evaluate(measure);
      const bad = (r.hits > 0 && !r.part) || (CENTRED.has(layout) && !r.part && (Math.abs(r.cx) > 0.02 || Math.abs(r.cy) > 0.02));
      if (bad) misses += 1;
      console.log(`${bad ? 'MISS' : 'ok  '} ${W}x${H} ${layout} ${JSON.stringify(r)}`);
      if (process.env.SHOT) await page.screenshot({ path: `${process.env.SHOT}/${W}-${layout}.png` });
    }
    await browser.close();
  }));
  process.exit(misses ? 1 : 0);
})();
