// What a companion's drawn face hands the browser (L-general-6460). Prints one JSON object. Env: BASE, SWEEPS (scratchpad/ui-sweeps).
const { boot } = require(process.env.SWEEPS + "/lib.js");
(async () => {
  const { browser, page } = await boot({ viewport: { width: 1280, height: 800 }, serviceWorkers: "block" });
  const out = await page.evaluate(() => {
    const pictures = (expr) => [...nameCharacterFigure("Zed", expr).querySelectorAll("img")].map((i) => decodeURIComponent(i.src));
    const faces = ["happy", "laughing", "serious", "love"].map(pictures);
    const all = faces.flat();
    const ids = (svg) => [...svg.matchAll(/ id="([^"]+)"/g)].map((m) => m[1]);
    const refs = (svg) => [...svg.matchAll(/(?:url\(#|href="#)([^")]+)/g)].map((m) => m[1]);
    const staged = [nameCharacterFigure("Mira", "angry", "draw"), nameCharacterFigure("Mira", "angry", "cut")];
    return {
      each: faces.map((f) => f.length),
      different: new Set(all).size,
      missing: all.filter((svg) => refs(svg).some((id) => !ids(svg).includes(id))).length,
      unused: all.filter((svg) => ids(svg).some((id) => !refs(svg).includes(id))).length,
      coloured: all.filter((svg) => refs(svg).length).length,
      staged,
      same: nameCharacterFigure("Mira", "angry").querySelectorAll("img").length,
    };
  });
  console.log(JSON.stringify(out));
  await browser.close();
})().catch((e) => { console.error(e); process.exit(1); });
