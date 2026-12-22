// Every Settings pane, every fold open: no two boxes touch, no control row breaks onto two lines at a desktop width,
// and a fold's words are level with its chevron. The owner's seven reports of 2026-12-22, asked of the whole surface.
// SCRATCH=<dir> BASE=<url> [W=700,1100,1440] node scratchpad/ui-sweeps/settingsspace1222.js
const { boot } = require("./lib.js");
(async () => {
  const o = await boot({ viewport: { width: 1000, height: 800 } });
  const page = o.page || o;
  await page.waitForTimeout(1200);
  await page.evaluate(() => openSettingsModal("preferences"));
  await page.waitForTimeout(1500);
  let bad = 0;
  for (const width of (process.env.W || "700,1100,1440").split(",").map(Number)) {
    await page.setViewportSize({ width, height: 900 });
    const found = await page.evaluate(async () => {
      const touching = [], broken = [], tilted = [];
      const shown = (e) => e.offsetWidth > 24 && e.offsetHeight > 14 && getComputedStyle(e).position !== "absolute";
      const boxed = (e) => {
        const s = getComputedStyle(e);
        return (s.backgroundColor !== "rgba(0, 0, 0, 0)" && s.backgroundColor !== "transparent") || (parseFloat(s.borderBottomWidth) && parseFloat(s.borderTopWidth) && parseFloat(s.borderLeftWidth));
      };
      //: The box a reader sees: the element itself, or the last (or first) boxed thing flush with its edge.
      const edge = (e, last) => {
        for (let at = e, n = 0; at && n < 6; n++) {
          if (boxed(at)) return at;
          const kids = [...at.children].filter(shown);
          at = kids.sort((a, b) => (last ? b.getBoundingClientRect().bottom - a.getBoundingClientRect().bottom : a.getBoundingClientRect().top - b.getBoundingClientRect().top))[0];
        }
        return null;
      };
      const name = (e) => (e.id ? `#${e.id}` : `${e.tagName.toLowerCase()}.${String(e.className).split(" ").slice(0, 2).join(".")}`);
      for (const tab of document.querySelectorAll("#settings-modal [data-section]")) {
        tab.click();
        await new Promise((r) => setTimeout(r, 250));
        const pane = document.querySelector("#settings-modal .settings-section:not(.hidden)");
        if (!pane) continue;
        for (const fold of pane.querySelectorAll("details")) fold.open = true;
        await new Promise((r) => setTimeout(r, 120));
        for (const parent of [pane, ...pane.querySelectorAll("*")]) {
          if (parent.closest("ul, table, svg, .seg, .segmented, .btn-group, .dock, button, label, .help-body")) continue;
          const kids = [...parent.children].filter(shown);
          for (let i = 1; i < kids.length; i++) {
            const a = edge(kids[i - 1], true), b = edge(kids[i], false);
            if (!a || !b || a === b) continue;
            //: Rows of one list share their hairline, a pane's title sits on its tab row, and keys stand in a line of text.
            const row = (e) => e.matches(".setting-check, .setting-row, .tool-row, kbd, code, .settings-pane-title, .pane-tabs-bar");
            if (row(a) && row(b)) continue;
            const ra = a.getBoundingClientRect(), rb = b.getBoundingClientRect();
            const gap = rb.top - ra.bottom;
            const across = Math.min(ra.right, rb.right) - Math.max(ra.left, rb.left);
            if (across > 8 && gap > -2 && gap < 4) touching.push(`${pane.id}: ${name(a)} / ${name(b)} ${Math.round(gap)}`);
          }
        }
        for (const control of pane.querySelectorAll(".setting-row > .setting-control:not(#storage-bar, :has(> #storage-bar))")) {
          const kids = [...control.children].filter((e) => e.offsetHeight);
          const rows = kids.map((e) => e.getBoundingClientRect());
          if (kids.length > 1 && kids.length < 4 && rows.some((r) => r.top >= rows[0].bottom)) broken.push(`${pane.id}: ${name(kids[0])} in ${control.offsetWidth}`);
        }
        for (const summary of pane.querySelectorAll("summary")) {
          const head = summary.querySelector("h3, h4") || summary;
          if (!summary.offsetHeight || summary.offsetHeight > 56) continue;
          const range = document.createRange();
          range.selectNodeContents(head);
          const t = range.getBoundingClientRect(), s = summary.getBoundingClientRect();
          const css = getComputedStyle(summary);
          const mid = (s.top + parseFloat(css.paddingTop) + s.bottom - parseFloat(css.paddingBottom)) / 2;
          if (t.height && Math.abs((t.top + t.bottom) / 2 - mid) > 1.5) tilted.push(`${pane.id}: ${head.textContent.trim().slice(0, 22)} ${((t.top + t.bottom) / 2 - mid).toFixed(1)}`);
        }
      }
      return { touching: [...new Set(touching)], broken: [...new Set(broken)], tilted: [...new Set(tilted)] };
    });
    bad += found.touching.length + found.broken.length + found.tilted.length;
    console.log(width, JSON.stringify(found, null, 1));
  }
  console.log(bad ? `FAIL ${bad}` : "OK");
  process.exit(bad ? 1 : 0);
})();
