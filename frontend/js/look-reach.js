// look-reach.js: the page material (Settings, Appearance, Page material). Lazy (lazy-entries.js `lookReach`, and with
// Settings): one tiny tile, a mask over the look's ink, laid over the page and its cards and under every bar, panel and
// window. Only behind the cards it was seen in the 10px between them. Nothing moves, so it is painted once. The chosen rule is kept in `materialCss`, which theme-boot.js adopts before first paint.
(() => {
  //: mulberry32: the same specks every time, so the tile is one picture and not a new one each load.
  let seed = 7;
  const rnd = () => {
    seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
  const rect = (x, y, w, h) => `<rect x='${x}' y='${y}' width='${w}' height='${h}'/>`;
  const line = (d) => `<path d='${d}' fill='none' stroke='#000' stroke-width='1'/>`;
  //: `n` marks of the given size at seeded places, kept whole inside the tile so its edges join.
  const scatter = (n, size, w, h) => Array.from({ length: n }, () => rect(Math.floor(rnd() * (size - w)), Math.floor(rnd() * (size - h)), w, h)).join("");
  //: Contour lines: eight uneven waves that run off one side of the tile and on at the other, and repeat down it, so no
  //: edge and no centre shows. The wave changes a little from line to line, as ground does.
  const contours = (side) => {
    const lines = [];
    for (let i = -1; i <= 8; i++) {
      const turn = (i / 8) * Math.PI * 2;
      const at = (j) => {
        const x = (j / 8) * Math.PI * 2;
        return [(j * side) / 8, ((i + 0.5) * side) / 8 + 13 * Math.sin(x + turn) + 7 * Math.sin(2 * x + 3 * Math.cos(turn))];
      };
      const fixed = (p) => p.map((v) => v.toFixed(1));
      const mid = (j) => fixed(at(j).map((v, k) => (v + at(j + 1)[k]) / 2));
      lines.push(line(`M${mid(-1)}${Array.from({ length: 9 }, (_, j) => `Q${fixed(at(j))} ${mid(j)}`).join("")}`));
    }
    return lines.join("");
  };
  //: [tile side in px, strength, marks]. The strength times the marks' share of the tile stays near 0.2%, which moves
  //: no text's contrast by 0.1 (tests/test_page_material_9050.py).
  const MATERIALS = {
    grain: () => [64, 0.085, scatter(110, 64, 1, 1)],
    linen: () => [12, 0.055, rect(1, 2, 4, 1) + rect(8, 7, 1, 2)],
    dots: () => [20, 0.14, "<circle cx='10' cy='10' r='1.1'/>"],
    grid: () => [40, 0.045, rect(0, 0, 40, 1) + rect(0, 1, 1, 39)],
    contours: () => [320, 0.06, contours(320)],
  };
  const svgMask = (width, height, marks) => {
    const svg = `<svg xmlns='http://www.w3.org/2000/svg' width='${width}' height='${height}'>${marks}</svg>`;
    return `url("data:image/svg+xml,${encodeURIComponent(svg).replace(/'/g, "%27")}") 0 0/${width}px ${height}px`;
  };
  const made = {};
  const tile = (name) => {
    if (!made[name]) {
      seed = 7;
      const [side, strength, marks] = MATERIALS[name]();
      made[name] = { strength, mask: svgMask(side, side, marks) };
    }
    return made[name];
  };
  //: Off in high contrast, under clear glass, in forced colours and on paper. The graph keeps its own ground.
  const css = (name) => {
    if (!MATERIALS[name]) return "";
    const { strength, mask } = tile(name);
    const page = ':root:not([data-contrast="on"]):not([data-glass-clear="on"]) body:not([data-tab="graph"])::before';
    const box = 'content: ""; position: fixed; inset: 0; z-index: calc(var(--layer-dock) - 1); pointer-events: none; background: var(--ink)';
    return `@media screen and (forced-colors: none) {${page} { ${box}; opacity: ${strength}; -webkit-mask: ${mask}; mask: ${mask}; }}`;
  };
  //: Each row of the select shows its own tile, stronger, so it is seen before it is chosen. Contours' tile is far wider
  //: than the chip, so its chip draws three small waves of its own.
  const swatches = () => {
    const waves = [4, 10, 16].map((y) => line(`M0 ${y}Q12 ${y - 5} 24 ${y}T48 ${y}`)).join("");
    return Object.keys(MATERIALS)
      .map((name) => {
        const mask = name === "contours" ? svgMask(48, 20, waves) : tile(name).mask;
        const chip = 'content: ""; flex: none; width: 3rem; height: 1.25rem; margin-left: auto; background: currentColor; opacity: 0.6';
        return `.select-option.material-${name}::after { ${chip}; -webkit-mask: ${mask}; mask: ${mask}; }`;
      })
      .join("\n");
  };

  const sheet = new CSSStyleSheet();
  document.adoptedStyleSheets = [...document.adoptedStyleSheets, sheet];
  const apply = () => {
    const name = bgArtOn() ? "none" : appearancePref("page-material");
    const rule = css(name);
    //: The boot's copy goes: this sheet holds what shows now.
    LOOK.cloth?.replaceSync("");
    sheet.replaceSync(rule);
    //: A preview is worn and never kept.
    if (!settingsLook.themePreview && !Object.keys(settingsLook.held).length && rule !== prefs.get("materialCss", "")) {
      if (rule) prefs.set("materialCss", rule);
      else prefs.remove("materialCss");
    }
  };
  LOOK.material = apply;
  LOOK.materialCss = css;
  const rows = new CSSStyleSheet();
  document.adoptedStyleSheets = [...document.adoptedStyleSheets, rows];
  rows.replaceSync(swatches());
  apply();
})();
