// **Subway reads at 40 and 500 notes** (L-graph-1510). Opens the graph, picks Subway, and measures in the
// running page: routes passing within 0.4 of a cell of a station that is not their end, routes crossing a line
// name's band, name bands meeting a station, the name size in screen px, and the fit zoom. Saves one PNG per
// run to OUT. BASE=..., VP=1280x800.
const { boot, OUT } = require('./lib.js');
const [W, H] = (process.env.VP || '1280x800').split('x').map(Number);
(async () => {
  const { browser, page } = await boot({ viewport: { width: W, height: H } });
  await page.evaluate(() => switchTab('graph'));
  await page.waitForTimeout(3000);
  await page.evaluate(() => { const e = document.getElementById('graph-layout'); e.value = 'subway'; e.dispatchEvent(new Event('change', { bubbles: true })); });
  await page.waitForTimeout(5000);
  const r = await page.evaluate(() => {
    const s = gcTab, t = s.tree, sw = t && t.subway;
    if (!sw) return { error: 'no subway tree', kind: s.layoutKind };
    const S = window.gcLayouts.subway, g = sw.grid;
    const seg = (p, q, x, y) => { const dx = q[0] - p[0], dy = q[1] - p[1], l = dx * dx + dy * dy; const u = l ? Math.max(0, Math.min(1, ((x - p[0]) * dx + (y - p[1]) * dy) / l)) : 0; return Math.hypot(x - p[0] - u * dx, y - p[1] - u * dy); };
    const edges = (s.links || s.edges || []).filter((e) => e.source && e.target && Number.isFinite(e.source.x));
    let onStation = 0, overName = 0;
    for (const e of edges) {
      const pts = S.route(e.source, e.target, sw.labels, edges.length <= 1200);
      for (const st of s.nodes) {
        if (st === e.source || st === e.target || !Number.isFinite(st.x)) continue;
        for (let i = 1; i < pts.length; i++) if (seg(pts[i - 1], pts[i], st.x, st.y) < g * 0.4) { onStation++; break; }
      }
      for (let i = 1; i < pts.length; i++) for (const q of sw.labels) if (S.hits(pts[i - 1], pts[i], q)) overName++;
    }
    let nameOnStation = 0;
    for (const q of sw.labels) for (const st of s.nodes) if (st.x > q[0] - 8 && st.x < q[2] + 8 && st.y > q[1] - 8 && st.y < q[3] + 8) nameOnStation++;
    const k = s.transform.k;
    return { notes: s.nodes.length, edges: edges.length, k: +k.toFixed(3), namePx: +(sw.font * k).toFixed(1), dotPx: +(Math.max(...s.nodes.map((n) => n.r || 0)) * 2 * k).toFixed(1), onStation, overName, nameOnStation, lines: sw.lines.map((l) => l.label.text) };
  });
  const file = `${OUT}/graphsubway-${W}x${H}-${r.notes}.png`;
  await page.screenshot({ path: file });
  console.log(JSON.stringify(r), file);
  await browser.close();
})();
