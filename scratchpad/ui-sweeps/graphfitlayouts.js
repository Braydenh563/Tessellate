// **Every layout's fitted drawing is centred and fills the free canvas** (L-graph-95; replaces
// graphfitmargins.js). For each layout (force, arc, arc with the minimap off, radial, tessellation)
// at 1280x800 and 2560x1440 it waits for the fit, then measures the drawn box (dots, names, topic
// plates, treemap cells) in the part of the canvas the open overlays leave (`gcFitInsets`).
// Pass: the box's centre is within 2% of the free area's centre on both axes, the limiting axis
// fills at least 90% of it, and no part of it lies under `#graph-zoom` or `#graph-minimap`.
// BASE=..., LAYOUTS=force,arc,... and VPS=1280x800,... narrow a run; exit 1 on any miss.
const { boot } = require('./lib.js');
const CASES = (process.env.LAYOUTS || 'force,arc,arc-nomap,radial,tessellation').split(',');
const VPS = (process.env.VPS || '1280x800,2560x1440').split(',').map((v) => v.split('x').map(Number));
(async () => {
  let misses = 0;
  for (const [W, H] of VPS) {
    for (const name of CASES) {
      const layout = name.replace('-nomap', '');
      const { browser, page } = await boot({ viewport: { width: W, height: H } });
      await page.evaluate((off) => { prefs.set('graph-minimap-corner', off ? 'off' : 'top-left'); }, name.endsWith('-nomap'));
      await page.evaluate(() => switchTab('graph'));
      await page.waitForTimeout(3000);
      await page.evaluate((L) => { const e = document.getElementById('graph-layout'); e.value = L; e.dispatchEvent(new Event('change', { bubbles: true })); }, layout);
      await page.waitForTimeout(5000);
      const r = await page.evaluate(() => {
        const s = gcTab, t = s.transform, c = s.canvas.getBoundingClientRect();
        let l = Infinity, rt = -Infinity, tp = Infinity, b = -Infinity;
        const add = (x0, y0, x1, y1) => { l = Math.min(l, t.applyX(x0)); rt = Math.max(rt, t.applyX(x1)); tp = Math.min(tp, t.applyY(y0)); b = Math.max(b, t.applyY(y1)); };
        for (const n of s.nodes) if (Number.isFinite(n.x)) add(n.x - (n.r || 6), n.y - (n.r || 6), n.x + (n.r || 6), n.y + (n.r || 6));
        for (const x of [...(s.labelBoxes || []), ...(s.topicPlates || [])]) add(x.left, x.top, x.right, x.bottom);
        //: An arc's drawing includes the half-ellipses over its baseline, which no dot or name box covers.
        if (s.layoutKind === 'arc') for (const k of s.tree?.links || []) {
          const a = k.source, c2 = k.target, rx = Math.abs(a.x - c2.x) / 2, ry = rx * ARC_FIT.rise * (k.riseBy ?? 1);
          add(Math.min(a.x, c2.x), Math.min(a.y, c2.y) - ry, Math.max(a.x, c2.x), Math.max(a.y, c2.y));
        }
        for (const x of s.tree?.treemap || []) add(x.x0, x.y0, x.x1, x.y1);
        const ins = gcFitInsets(s, false);
        const free = { left: ins.left || 0, right: c.width - (ins.right || 0), top: ins.top || 0, bottom: c.height - (ins.bottom || 0) };
        const fw = free.right - free.left, fh = free.bottom - free.top;
        const under = [];
        for (const sel of ['#graph-zoom', '#graph-minimap']) {
          const el = document.querySelector(sel);
          //: A minimap faded out because every note is in view (`graph-minimap-redundant`) covers nothing.
          if (!el || !el.getClientRects().length || +getComputedStyle(el).opacity === 0) continue;
          const q = el.getBoundingClientRect();
          const o = { left: q.left - c.left, right: q.right - c.left, top: q.top - c.top, bottom: q.bottom - c.top };
          if (l < o.right && rt > o.left && tp < o.bottom && b > o.top) under.push(sel);
        }
        return {
          k: +t.k.toFixed(3), cx: +(((l + rt) / 2 - (free.left + fw / 2)) / fw).toFixed(3), cy: +(((tp + b) / 2 - (free.top + fh / 2)) / fh).toFixed(3),
          fill: +Math.max((rt - l) / fw, (b - tp) / fh).toFixed(3), under, n: s.nodes.length, free: [Math.round(fw), Math.round(fh)],
        };
      });
      const bad = Math.abs(r.cx) > 0.02 || Math.abs(r.cy) > 0.02 || r.fill < 0.9 || r.under.length;
      if (bad) misses += 1;
      console.log(`${bad ? 'MISS' : 'ok  '} ${W}x${H} ${name} ${JSON.stringify(r)}`);
      await browser.close();
    }
  }
  process.exit(misses ? 1 : 0);
})();
