// The edge of every glass pane, in the running app (tests/test_glass_edge_1227.py). One JSON line.
const { boot } = require(process.env.SWEEPS + "/lib.js");
const KINDS = { thick: ["100", "14"], frosted: ["70", "24"], light: ["35", "8"], clear: ["5", "0"] };
(async () => {
  const { browser, page } = await boot({ viewport: { width: 1280, height: 800 } });
  const panes = (where) => page.evaluate((where) => {
    const named = ".card, .glass, .modal-card, .dash-head, .quick-link, .chat-dock, .action-menu, header#top-bar, #status-bar, .wb-topbar";
    const seen = [];
    for (const el of document.querySelectorAll("body *")) {
      const style = getComputedStyle(el);
      // A row of tabs draws the line it stands on; that is the row's, not an edge.
      if (!el.getClientRects().length || el.matches(".pane-tabs-bar") || !(el.matches(named) || style.backdropFilter !== "none")) continue;
      const layer = getComputedStyle(el, "::before");
      const holds = layer.content !== "none" && layer.zIndex === "-1" && style.isolation === "isolate" && layer.backdropFilter !== "none";
      seen.push({
        where, el: el.id || el.className, kind: document.documentElement.dataset.glassKind, mode: document.documentElement.dataset.mode,
        inset: /inset/.test(style.boxShadow) && !el.matches(":focus-within"),
        layer: holds ? { inset: layer.top, line: layer.borderTopWidth === style.borderTopWidth, corner: layer.borderTopLeftRadius === style.borderTopLeftRadius } : null,
      });
    }
    return seen;
  }, where);
  const dress = (mode, kind) => page.evaluate(([mode, opacity, blur]) => {
    for (const [key, value] of [["theme", mode], ["glass", "on"], ["bgArt", "on"], ["glass-sheen", "on"], ["glass-opacity", opacity], ["glass-blur", blur]]) localStorage.setItem(key, value);
    applyAppearance();
  }, [mode, ...KINDS[kind]]);
  const out = [];
  for (const mode of ["dark", "light"]) {
    for (const kind of Object.keys(KINDS)) {
      await dress(mode, kind);
      for (const tab of kind === "thick" ? ["dashboard", "notes", "library", "timeline", "chat"] : ["notes", "dashboard"]) {
        await page.evaluate((tab) => switchTab(tab), tab);
        await page.waitForTimeout(kind === "thick" && mode === "dark" ? 900 : 250);
        out.push(...await panes(tab));
      }
    }
  }
  // Last, in both themes: a dial moved from outside leaves Settings asking before it shuts.
  await page.evaluate(() => openSettingsModal("general"));
  await page.waitForTimeout(700);
  for (const mode of ["light", "dark"]) {
    await dress(mode, "thick");
    out.push(...await panes("settings"));
  }
  console.log(JSON.stringify(out));
  await browser.close();
})();
