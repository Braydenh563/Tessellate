// A look whose rules are not here yet (your own, or one from the lazy sheet, arriving from the notebook) keeps the
// look showing until they are: never a frame of `data-palette` with no rules. usage: BASE=... node colourlook.js
process.env.THEME ||= "dark";
const lib = require("./lib.js");
(async () => {
  const { browser, page } = await lib.boot({ viewport: { width: 1440, height: 900 } });
  let bad = 0;
  for (const id of ["own", "fjord"]) {
    const got = await page.evaluate(async (id) => {
      applyPalette("sage", false);
      prefs.remove("lookCss");
      LOOK.text = null;
      if (id === "own") prefs.set("palette-own", prefs.get("palette-own", "") || "#2f6b4f/monochromatic");
      const root = document.documentElement;
      const seen = [];
      const watch = new MutationObserver(() => seen.push([root.dataset.palette, prefs.get("lookCss", "").includes(`="${root.dataset.palette}"]`)]));
      watch.observe(root, { attributes: true, attributeFilter: ["data-palette"] });
      applyPalette(id, false);
      const first = root.dataset.palette;
      for (let i = 0; i < 100 && root.dataset.palette !== id; i++) await new Promise((r) => setTimeout(r, 50));
      watch.disconnect();
      return { first, last: root.dataset.palette, bare: seen.filter(([p, ruled]) => p === id && !ruled).length };
    }, id);
    const ok = got.first === "sage" && got.last === id && !got.bare;
    if (!ok) bad++;
    console.log(ok ? "ok  " : "BAD ", id, JSON.stringify(got));
  }
  await browser.close();
  process.exit(bad ? 1 : 0);
})();
