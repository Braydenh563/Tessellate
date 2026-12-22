// What comes first in each Settings pane stands off the tab row, and the ring of a note jumped to in the rows list is
// whole. SCRATCH=<dir> BASE=<url> node scratchpad/ui-sweeps/firstgap1222.js
const { boot } = require("./lib.js");
(async () => {
  let bad = 0;
  for (const [width, height] of [[1440, 900], [390, 844]]) {
    const o = await boot({ viewport: { width, height } });
    const page = o.page || o;
    await page.waitForTimeout(2500);
    const id = await page.evaluate(async () => {
      await apiJson("/entries", { method: "POST", body: JSON.stringify({ content: "# Ring check first\n\nwords" }) });
      const made = await apiJson("/entries", { method: "POST", body: JSON.stringify({ content: "# Ring check\n\nwords" }) });
      switchTab("notes");
      await (window.loadEntries || window.refreshEntries)?.();
      await new Promise((r) => setTimeout(r, 1200));
      setNotesViewMode("rows");
      return (made.entry || made).id;
    });
    await page.evaluate((n) => { flashEntry(n); }, id);
    await page.waitForSelector("#entry-list li.flash", { timeout: 8000 }).catch(() => {});
    const ring = await page.evaluate(() => {
      const li = document.querySelector("#entry-list li.flash");
      if (!li) return null;
      const s = getComputedStyle(li), r = li.getBoundingClientRect(), box = li.parentElement.getBoundingClientRect();
      const out = parseFloat(s.outlineOffset) + parseFloat(s.outlineWidth);
      return { rows: li.parentElement.classList.contains("is-rows"), out, clipped: r.left - out < box.left || r.right + out > box.right };
    });
    if (process.env.SHOT) await page.screenshot({ path: `${process.env.SHOT}-ring-${width}.png` });
    console.log(width, "ring", JSON.stringify(ring));
    if (!ring || (ring.rows && ring.clipped)) bad++;
    await page.evaluate(() => openSettingsModal("preferences"));
    await page.waitForTimeout(1500);
    const panes = await page.evaluate(async () => {
      const out = {};
      for (const tab of document.querySelectorAll("#settings-modal [data-section]")) {
        tab.click();
        await new Promise((r) => setTimeout(r, 350));
        const pane = document.querySelector("#settings-modal .settings-section:not(.hidden)");
        const bar = pane?.querySelector(":scope > .pane-tabs-bar");
        if (!bar || !bar.offsetHeight) continue;
        let next = bar.nextElementSibling;
        while (next && !next.offsetHeight) next = next.nextElementSibling;
        if (next) out[pane.id] = [Math.round(next.getBoundingClientRect().top - bar.getBoundingClientRect().bottom), next.className.slice(0, 30)];
      }
      return out;
    });
    console.log(width, JSON.stringify(panes));
    if (!Object.keys(panes).length || Object.values(panes).some(([gap]) => gap < 12)) bad++;
    await (o.browser || page.context().browser()).close();
  }
  console.log(bad ? "FAIL" : "OK");
  process.exit(bad ? 1 : 0);
})();
