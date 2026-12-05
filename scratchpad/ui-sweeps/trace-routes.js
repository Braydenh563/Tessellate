// Trace: camera fits every route, a dashed route is clickable, arrowheads read at min and max zoom.
const { boot } = require('./lib.js');
(async () => {
  const { browser, page } = await boot({ viewport: { width: 1440, height: 900 } });
  await page.evaluate(() => switchTab('graph'));
  await page.waitForTimeout(3500);
  // find a pair with 2+ routes
  const pair = await page.evaluate(async () => {
    const ids = gcTab.nodes.filter((n) => Number.isInteger(Number(n.id))).map((n) => n.id);
    for (let i = 0; i < 60; i++) {
      const a = ids[(i * 7) % ids.length], b = ids[(i * 13 + 5) % ids.length];
      if (a === b) continue;
      const r = await apiJson(`/graph/path?source=${a}&target=${b}`).catch(() => null);
      if (r && r.found && r.routes && r.routes.length >= 2 && r.routes[0].steps.length >= 3) return { a, b, n: r.routes.length };
    }
    return null;
  });
  console.log('pair', JSON.stringify(pair));
  if (!pair) { await browser.close(); return; }
  await page.evaluate(async (p) => { setTraceEnd('from', p.a); setTraceEnd('to', p.b); await runTrace(); }, pair);
  await page.waitForTimeout(1500);
  const fit = await page.evaluate(() => {
    const s = gcTab, t = s.transform, r = s.canvas.getBoundingClientRect();
    const pts = graphTraceRoutes.flatMap((x) => x.nodes).map((n) => s.byId.get(n.id)).filter(Boolean).map((n) => [n.x * t.k + t.x, n.y * t.k + t.y]);
    return { w: r.width, h: r.height, k: +t.k.toFixed(2), minX: Math.min(...pts.map((p) => p[0])) | 0, maxX: Math.max(...pts.map((p) => p[0])) | 0, minY: Math.min(...pts.map((p) => p[1])) | 0, maxY: Math.max(...pts.map((p) => p[1])) | 0, routes: graphTraceRoutes.length };
  });
  console.log('fit', JSON.stringify(fit));
  // click an alternate route's segment mid-point not shared with the chosen one
  const target = await page.evaluate(() => {
    const s = gcTab, t = s.transform, r = s.canvas.getBoundingClientRect();
    const own = new Set(graphTraceRoutes[graphTraceIndex].steps.map((x) => x.source + '>' + x.target));
    for (let i = 0; i < graphTraceRoutes.length; i++) {
      if (i === graphTraceIndex) continue;
      for (const st of graphTraceRoutes[i].steps) {
        if (own.has(st.source + '>' + st.target)) continue;
        const a = s.byId.get(st.source), b = s.byId.get(st.target);
        if (!a || !b) continue;
        return { i, x: r.left + ((a.x + b.x) / 2) * t.k + t.x, y: r.top + ((a.y + b.y) / 2) * t.k + t.y };
      }
    }
    return null;
  });
  console.log('target', JSON.stringify(target));
  if (target) {
    await page.mouse.move(target.x, target.y); await page.waitForTimeout(150); await page.mouse.click(target.x, target.y);
    await page.waitForTimeout(500);
    console.log('index after click', await page.evaluate(() => graphTraceIndex), 'expected', target.i);
  }
  // arrowheads: count route-coloured pixels around a step mid-point at min and max zoom
  for (const k of [0.25, 2.5]) {
    const info = await page.evaluate(async (k) => {
      const s = gcTab;
      const st = graphTraceRoutes[graphTraceIndex].steps[0];
      const a = s.byId.get(st.source), b = s.byId.get(st.target);
      const r = s.canvas.getBoundingClientRect();
      const mx = (a.x + b.x) / 2, my = (a.y + b.y) / 2;
      s.svg.call(s.zoom.transform, d3.zoomIdentity.translate(r.width / 2 - mx * k, r.height / 2 - my * k).scale(k));
      await new Promise((res) => setTimeout(res, 600));
      return { len: Math.hypot(a.x - b.x, a.y - b.y) * k, cx: r.left + r.width / 2, cy: r.top + r.height / 2 };
    }, k);
    await page.screenshot({ path: `/tmp/claude-0/trace-k${k}.png`, clip: { x: info.cx - 100, y: info.cy - 100, width: 200, height: 200 } });
    console.log('zoom', k, 'step length px', Math.round(info.len));
  }
  await browser.close();
})();
