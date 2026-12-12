// Which notes on a big map have a readable name, at the overview and zoomed in.
//
// A map is read by its landmarks: the best-connected notes. On the 417-note
// fixture (`scratchpad/graph-fixture.js 400 1200`) the canvas renderer drew
// no label at all at the fitted zoom (k 0.49, above GC_LABEL_ALL_MAX so the
// zoom gate applied), and zoomed in to k 2 it drew 30 of 259 wanted, mostly
// on the thin edge of the map: a label is placed under its dot or not at
// all, and in the dense middle, where the hubs are, "under" always lands on
// another dot. This measures, from the renderer's own placed boxes
// (`__graphDebug`):
//
//   drawn     labels placed this frame
//   hubs      of the ten best-connected notes in view, how many are named
//   overlaps  placed boxes that overlap each other (must stay 0)
//   onDots    placed boxes that cover a dot in view other than their own (must
//             stay 0; a dot just past the window's edge is not drawn)
//
// at the fit and at k about 2. The gate: at the fit, at least 6 of the top ten
// named; zoomed, at least 8 of 10 and more labels than before; 0 overlaps and
// 0 labels on a dot in both.
//
//   BASE=http://127.0.0.1:8797 PLAYWRIGHT_BROWSERS_PATH=/opt/pw-browsers \
//     node scratchpad/ui-sweeps/graphlabels.js
const { boot } = require('./lib.js');

const results = [];
const check = (label, ok, detail) => {
  results.push(Boolean(ok));
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${label}${detail ? '  ' + detail : ''}`);
};

function read(page) {
  return page.evaluate(() => {
    const s = gcTab;
    const t = s.transform;
    const k = t.k;
    const w = s.dims.w;
    const h = s.dims.h;
    const inView = (n) => {
      const x = n.x * k + t.x;
      const y = n.y * k + t.y;
      return x >= 0 && x <= w && y >= 0 && y <= h;
    };
    const boxes = s.labelBoxes;
    const named = new Set(boxes.map((b) => b.id));
    const deg = (n) => (s.adj.get(n.id) || { size: 0 }).size;
    const top = s.nodes.filter(inView).sort((a, b) => deg(b) - deg(a)).slice(0, 10);
    let overlaps = 0;
    for (let i = 0; i < boxes.length; i++) {
      for (let j = i + 1; j < boxes.length; j++) {
        const a = boxes[i];
        const b = boxes[j];
        if (a.left < b.right && a.right > b.left && a.top < b.bottom && a.bottom > b.top) overlaps += 1;
      }
    }
    let onDots = 0;
    for (const box of boxes) {
      if (box.rank < 2 || box.landmark) continue;
      for (const n of s.nodes) {
        if (n.id === box.id || !Number.isFinite(n.x) || !inView(n)) continue;
        const r = n.r * (s.dotScale || 1) + (n._grow || 0); // the drawn radius (L-graph-36)
        const nx = Math.max(box.left, Math.min(n.x, box.right));
        const ny = Math.max(box.top, Math.min(n.y, box.bottom));
        if ((nx - n.x) ** 2 + (ny - n.y) ** 2 < r * r) { onDots += 1; break; }
      }
    }
    //: Names drawn shorter than the note's preview (the server's 40 characters), and their mean
    //: length (L-graph-61: every name was cut at 26 to 36 whatever the room).
    const texts = boxes.map((b) => (s.byId.get(b.id) || {})._labelText || '');
    const cut = boxes.filter((b, i) => texts[i].length < ((s.byId.get(b.id) || {}).preview || '').length).length;
    const chars = texts.length ? Math.round(texts.reduce((a, x) => a + x.length, 0) / texts.length) : 0;
    return { k: Math.round(k * 100) / 100, inView: s.nodes.filter(inView).length, drawn: boxes.length, cut, chars, wanted: s.labelsWanted, hubs: top.filter((n) => named.has(n.id)).length, overlaps, onDots };
  });
}

//: **WALK=1: the zoom walk at 2,000 notes** (L-graph-65: 12 names at the fit, 2 at k 1, 0 at k 1.52). Built
//: with `graph-fixture.js 2000 4000`; zooms about the middle to each step, waits WAIT ms (default 4,000) for
//: the names to settle, and prints names, notes in view, hubs named and the median dot radius on screen.
//: The gate: no step below the fit's count of names, 0 overlaps, 0 names on a dot.
async function walk(page) {
  const steps = [0, 0.72, 1, 1.52, 2.1, 3.66];
  const rows = [];
  for (const k of steps) {
    if (k) {
      await page.evaluate((to) => {
        const s = gcTab;
        const t = s.transform;
        const cx = s.dims.w / 2;
        const cy = s.dims.h / 2;
        const wx = (cx - t.x) / t.k;
        const wy = (cy - t.y) / t.k;
        d3.select(s.canvas).call(s.zoom.transform, d3.zoomIdentity.translate(cx - wx * to, cy - wy * to).scale(to));
      }, k);
    }
    await page.waitForTimeout(Number(process.env.WAIT) || 4000);
    const row = await read(page);
    row.dotPx = await page.evaluate(() => {
      const s = gcTab;
      const t = s.transform;
      const r = s.nodes.filter((n) => { const x = n.x * t.k + t.x; const y = n.y * t.k + t.y; return x >= 0 && x <= s.dims.w && y >= 0 && y <= s.dims.h; })
        .map((n) => n.r * (s.dotScale || 1) * t.k).sort((a, b) => a - b);
      return Math.round((r[r.length >> 1] || 0) * 10) / 10;
    });
    //: The share of the canvas the dots in view would cover at their layout size (`gcDotScale`'s `cover`).
    row.cover = await page.evaluate(() => {
      const s = gcTab;
      const t = s.transform;
      let sum = 0;
      for (const n of s.nodes) { const x = n.x * t.k + t.x; const y = n.y * t.k + t.y; if (x >= 0 && x <= s.dims.w && y >= 0 && y <= s.dims.h) sum += (n.r * t.k) ** 2; }
      return Math.round((Math.PI * sum * 1000) / (s.dims.w * s.dims.h)) / 1000;
    });
    console.log('walk  ', JSON.stringify(row));
    rows.push(row);
  }
  const fit = rows[0].drawn;
  check('every zoom names at least the fit\'s count', rows.every((r) => r.drawn >= fit), rows.map((r) => r.drawn).join(' '));
  check('no two names overlap at any zoom', rows.every((r) => r.overlaps === 0), rows.map((r) => r.overlaps).join(' '));
  check('no name covers another dot at any zoom', rows.every((r) => r.onDots === 0), rows.map((r) => r.onDots).join(' '));
}

(async () => {
  const { browser, page } = await boot(process.env.PHONE ? { viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true } : {});
  if (process.env.WALK) {
    await page.evaluate(() => switchTab('graph'));
    await page.waitForTimeout(Number(process.env.SETTLE) || 15000);
    await page.mouse.move(5, 5);
    await walk(page);
    await browser.close();
    const failed = results.filter((x) => !x).length;
    console.log(`${results.length - failed}/${results.length} checks passed`);
    process.exit(failed ? 1 : 0);
  }
  await page.evaluate(() => switchTab('graph'));
  await page.evaluate(() => {
    const box = document.getElementById('graph-labels');
    if (box && !box.checked) { box.checked = true; box.dispatchEvent(new Event('change', { bubbles: true })); }
  });
  await page.waitForTimeout(8000);
  await page.mouse.move(5, 5);
  const fit = await read(page);
  console.log('fit   ', JSON.stringify(fit));
  if (process.env.SHOTS) await page.screenshot({ path: `${process.env.SHOTS}/graph-labels-fit-${process.env.TAG || 'run'}.png` });
  check('at the fit, most of the ten best-connected notes in view are named', fit.hubs >= 6, `${fit.hubs}/10`);
  check('at the fit, no two labels overlap', fit.overlaps === 0, `${fit.overlaps}`);
  check('at the fit, no label covers another dot', fit.onDots === 0, `${fit.onDots}`);

  await page.evaluate(() => {
    const s = gcTab;
    const c = s.canvas;
    const t = s.transform;
    // Zoom to k 2 about the middle of the view.
    const cx = s.dims.w / 2;
    const cy = s.dims.h / 2;
    const wx = (cx - t.x) / t.k;
    const wy = (cy - t.y) / t.k;
    d3.select(c).call(s.zoom.transform, d3.zoomIdentity.translate(cx - wx * 2, cy - wy * 2).scale(2));
  });
  await page.waitForTimeout(800);
  const zoom = await read(page);
  console.log('zoomed', JSON.stringify(zoom));
  if (process.env.SHOTS) await page.screenshot({ path: `${process.env.SHOTS}/graph-labels-zoom-${process.env.TAG || 'run'}.png` });
  check('zoomed to 2x, at least 8 of the ten best-connected notes in view are named', zoom.hubs >= 8, `${zoom.hubs}/10`);
  check('zoomed to 2x, half again the 31 labels the under-only placement managed', zoom.drawn >= 46, `${zoom.drawn} of ${zoom.wanted}`);
  check('zoomed, no two labels overlap', zoom.overlaps === 0, `${zoom.overlaps}`);
  check('zoomed, no label covers another dot', zoom.onDots === 0, `${zoom.onDots}`);

  await browser.close();
  const failed = results.filter((x) => !x).length;
  console.log(`${results.length - failed}/${results.length} checks passed`);
  process.exit(failed ? 1 : 0);
})().catch((e) => { console.log('ERR ' + e.stack); process.exit(1); });
