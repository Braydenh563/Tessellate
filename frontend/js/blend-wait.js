// blend-wait.js: what a page of the blended design shows while it is on its way: its own shape, the last time it was open here.
// Words are bars where the words will be, a picture is its colour, the map is its tiles, which light one subject at a time.
// `pageArrives` (navigation-tabs.js) says when; page-outline.js asks `pageArrives.shape` for the drawing, and draws its own without it.

blend.wait = {};
blend.wait.MOST = 220;
//: A shape is a page at one width in one look. The last few are kept: no words, only where they stood.
blend.wait.KEPT = 24;
//: The page, and which of its pages: a Library's kind, a part of Notes, a section of Settings.
blend.wait.name = (page) => {
  if (!page.id) return `settings/${currentSettingsSection}`;
  const part = page.id === "tab-library" ? [...page.children].find((el) => el.id.startsWith("library-view-") && !el.classList.contains("hidden"))?.id : page.id === "tab-notes" ? activeNotesSection() : "";
  return part ? `${page.id}/${part}` : page.id;
};
blend.wait.at = (page) => [blend.wait.name(page), innerWidth, ...["mode", "palette", "fontsize", "density"].map((look) => document.documentElement.dataset[look]), page.id === "tab-library" ? prefs.get("libraryView", "") : ""].join("|");

//: **Reading.** One walk over what is in the window, the layout already settled: bars for lines of words, a block for anything
//: with a ground of its own, the tiles as they are.
blend.wait.read = (page) => {
  const found = [], colours = [];
  const tint = (colour) => (colours.includes(colour) ? colours.indexOf(colour) : colours.push(colour) - 1);
  const range = document.createRange();
  const add = (kind, box, ...rest) => found.length < blend.wait.MOST && found.push([kind, ...[box.left, box.top, box.width, box.height].map(Math.round), ...rest]);
  //: A dark ground (the one thing to press, the day you are on) is not what a page looks like from far off.
  const quiet = (colour) => {
    const [a, b, c] = (colour.match(/[\d.]+/g) || []).map(Number);
    //: Said as red, green and blue, or by how light it is.
    const light = colour.startsWith("rgb") ? (a + b + c) / 765 : colour.startsWith("color(") ? (a + b + c) / 3 : a > 1 ? a / 100 : a;
    return (document.documentElement.dataset.mode === "dark" ? 1 - light : light) > 0.43;
  };
  const words = (el, look, clip) => {
    let lines = 0, last = {};
    const size = parseFloat(look.fontSize);
    for (const node of el.childNodes) {
      if (node.nodeType !== 3 || !node.data.trim()) continue;
      range.selectNodeContents(node);
      for (const box of range.getClientRects()) {
        const left = Math.max(box.left, clip.left), width = Math.min(box.right, clip.right) - left;
        const mid = (box.top + box.bottom) / 2;
        if (width < 6 || mid < clip.top || mid > clip.bottom || ++lines > 4) continue;
        //: Words cut short are said twice on their line: whole, and as far as they show.
        if (Math.abs(last.mid - mid) < 4 && left < last.right - 2) continue;
        last = { mid, right: left + width };
        const tall = Math.max(8, size * 0.62);
        add("w", { left, top: mid - tall / 2, width, height: tall });
      }
    }
  };
  //: A picture that fills a ground already drawn is that ground, with its corners.
  const stands = (box) => found.at(-1)?.[0] === "f" && Math.abs(found.at(-1)[1] - box.left) + Math.abs(found.at(-1)[2] - box.top) + Math.abs(found.at(-1)[3] - box.width) < 6;
  const walk = (el, clip) => {
    if (el.matches(".hidden, .tab-placeholder, .skeleton, i, option, script, template")) return;
    const box = el.getBoundingClientRect();
    if (box.top > innerHeight || (box.height && box.bottom < 0)) return;
    const look = getComputedStyle(el);
    if (look.display === "none" || look.visibility === "hidden" || look.opacity === "0") return;
    if (el.tagName === "svg") return tiles(el);
    if (el.matches("img, canvas, video, iframe") && box.width > 24) return void (stands(box) || add("f", box, -1, parseFloat(look.borderTopLeftRadius) || 0));
    //: A ground as large as the page is the page's, not a thing on it.
    const own = !/, 0\)$|transparent/.test(look.backgroundColor) && box.width > 20 && box.height > 16 && !(box.width > innerWidth * 0.7 && box.height > innerHeight * 0.6);
    if (own) add("f", box, quiet(look.backgroundColor) ? tint(look.backgroundColor) : -1, Math.min(24, parseFloat(look.borderTopLeftRadius) || 0));
    //: What a box cuts off is not seen, and neither is its bar.
    const inner = look.overflowX === "visible" ? clip : { left: Math.max(clip.left, box.left), top: Math.max(clip.top, box.top), right: Math.min(clip.right, box.right), bottom: Math.min(clip.bottom, box.bottom) };
    words(el, look, inner);
    for (const part of el.children) walk(part, inner);
  };
  const tiles = (svg) => {
    const parts = svg.querySelectorAll(".blend-subject");
    if (!parts.length || !svg.getScreenCTM()) return;
    const { a, d, e, f } = svg.getScreenCTM();
    for (const part of parts) {
      const own = [...part.querySelectorAll(".blend-tile")];
      if (!own.length) continue;
      const put = (tile) => tile.getAttribute("points").split(/[\s,]+/).map((n, i) => Math.round(i % 2 ? n * d + f : n * a + e)).join(" ");
      const by = Object.groupBy ? Object.groupBy(own, (tile) => getComputedStyle(tile).fill) : { [getComputedStyle(own[0]).fill]: own };
      found.push(["t", ...Object.entries(by).flatMap(([colour, list]) => [tint(colour), list.map(put).join("M")])]);
    }
  };
  for (const part of page.children) walk(part, { left: 0, top: 0, right: innerWidth, bottom: innerHeight });
  return found.length > 2 ? [found, colours] : null;
};
//: A page is looked at once it is whole, and the map comes last: again a little after it opened, if you are still there.
blend.wait.later = () => {
  clearTimeout(blend.wait.due);
  blend.wait.due = setTimeout(() => pageArrives.after(() => {
    const page = $(`tab-${document.body.dataset.tab}`);
    if (page?.checkVisibility() && !page.matches(".tab-loading")) blend.wait.keep(page);
  }), 2500);
};
blend.wait.keep = (page) => {
  if (document.hidden) return; //: put away scrolled, it is not how it opens
  //: Half drawn is not its shape either: asked again when what it waits for is in.
  const half = [...page.querySelectorAll(".skeleton")].some((el) => el.checkVisibility() && el.getBoundingClientRect().top < innerHeight);
  if (half) return void setTimeout(() => page.checkVisibility() && blend.wait.keep(page), 1500);
  const shape = blend.wait.read(page);
  if (!shape) return;
  const kept = prefs.json("blendShapes", {});
  const at = blend.wait.at(page);
  delete kept[at];
  kept[at] = shape;
  for (const old of Object.keys(kept).slice(0, -blend.wait.KEPT)) delete kept[old];
  prefs.setJSON("blendShapes", kept);
};

//: **Drawing.** One picture over the window, so it costs one layer; it breathes as a whole, and stands still for whoever asked.
blend.wait.draw = (ph, page) => {
  const [found, colours] = prefs.json("blendShapes", {})[blend.wait.at(page)] || blend.wait.guess(page);
  const svg = blend.svg("svg", { class: "blend-wait", "aria-hidden": "true" });
  let turn = 0;
  for (const [kind, ...rest] of found) {
    if (kind === "t") {
      const group = blend.svg("g", { class: "blend-wait-tiles" }, svg);
      group.style.animationDelay = `${120 * turn++}ms`;
      for (let i = 0; i < rest.length; i += 2) {
        const d = `M${rest[i + 1].split("M").join("ZM")}Z`;
        blend.svg("path", { class: "blend-wait-edge", d }, svg);
        blend.svg("path", { d, fill: colours[rest[i]] }, group);
      }
      continue;
    }
    const [x, y, width, height, colour, round] = rest;
    const bar = blend.svg("rect", { x, y, width, height, rx: kind === "w" ? Math.min(6, height / 2) : round, class: kind === "w" || !(colour >= 0) ? "is-word" : "is-face" }, svg);
    if (kind === "f" && colour >= 0) bar.style.fill = colours[colour];
  }
  ph.replaceChildren(svg);
  Object.assign(ph.style, { position: "fixed", inset: "0", maxWidth: "none", margin: "0", display: "block" });
  return true;
};
//: Never open here before: a name, and rows under it, where every page of this design begins.
blend.wait.guess = (page) => {
  const box = page.getBoundingClientRect(), found = [];
  const beside = document.querySelector(".blend-side")?.getBoundingClientRect().right || 0;
  const left = Math.round(Math.max(box.left, beside) + (blend.wide.matches ? 48 : 20));
  const across = Math.min(box.right - left - 20, 640);
  const top = Math.round(Math.max(box.top, 0) + 112);
  found.push(["w", left, top, Math.round(across * 0.36), 16]);
  for (let y = top + 56, i = 0; y < innerHeight - 40 && i < 9; y += 64, i++) found.push(["w", left, y, Math.round(across * [0.62, 0.48, 0.7][i % 3]), 11], ["w", left, y + 22, Math.round(across * [0.3, 0.22, 0.26][i % 3]), 9]);
  return [found, []];
};
