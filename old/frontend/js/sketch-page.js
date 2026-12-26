// sketch-page.js: the page a quick sketch is drawn on: its size, its paper, its pattern and a picture under the ink (the
// owner, 2026-12-22: "expanded a bit"). One button at the foot names the page and opens the one panel that changes it;
// they were two rows of the ⋯ menu and a fixed 960 by 600 before.
//
// `SketchParts.page(P)` is called by sketch-pad.js as it builds. A change of page is a step Undo takes back, like a mark.

(() => {
  "use strict";
  const parts = (window.SketchParts = window.SketchParts || {});
  const SIZES = [
    { id: "landscape", label: "Landscape", w: 960, h: 600 },
    { id: "portrait", label: "Portrait", w: 600, h: 960 },
    { id: "square", label: "Square", w: 720, h: 720 },
    { id: "wide", label: "Wide", w: 1200, h: 600 },
  ];
  const PATTERNS = [["plain", "Plain"], ["dots", "Dots"], ["grid", "Grid"], ["lines", "Lines"]];
  const PAPERS = [["#ffffff", "White"], ["#fdf6e3", "Cream"], ["#e8edf3", "Mist"], ["#1f2430", "Slate"], ["none", "See-through"]];
  const STEP = 24;

  const sizeOf = (doc) => SIZES.find((s) => s.w === doc.w && s.h === doc.h);

  //: The size nearest a picture's own shape, so a tall photo opens on a tall page.
  function sizeFor(width, height) {
    const shape = (s) => Math.abs(Math.log((s.w / s.h) / (width / height)));
    return SIZES.reduce((best, s) => (shape(s) < shape(best) ? s : best));
  }

  //: A new page stands the way the room for it does; near square keeps the wide one.
  const pageFor = (width, height) => (height > width * 1.15 ? [600, 960] : [960, 600]);

  //: The same drawing on another size of page: about the same centre, and made smaller only when it would not fit.
  function resized(doc, w, h) {
    const { boxOf, fit } = parts.ink;
    const from = { x: 0, y: 0, w: doc.w, h: doc.h };
    const b = boxOf(doc.ops);
    const [dx, dy] = [(w - doc.w) / 2, (h - doc.h) / 2];
    const cut = b && (Math.max(0, b.x) + dx < 0 || Math.max(0, b.y) + dy < 0 || Math.min(doc.w, b.x + b.w) + dx > w || Math.min(doc.h, b.y + b.h) + dy > h);
    const k = cut ? Math.min(w / doc.w, h / doc.h) : 1;
    const to = { x: (w - doc.w * k) / 2, y: (h - doc.h * k) / 2, w: doc.w * k, h: doc.h * k };
    return { w, h, ops: doc.ops.map((op) => fit(op, from, to)) };
  }

  Object.assign(parts, { pages: { SIZES, PATTERNS, PAPERS, sizeOf, sizeFor, pageFor, resized } });

  //: The pad this file is part of, and what it builds with: one pad stands at a time (sketch-pad.js), so its parts are
  //: this file's own functions.
  let P = null;
  let { S, h, icon } = {};
  let part = {};

  // Painting

  function ruled(ctx, doc) {
    const light = doc.paper !== "none" && parts.tint.luma(doc.paper) < 0.3;
    ctx.fillStyle = ctx.strokeStyle = light ? "rgba(255, 255, 255, 0.22)" : "rgba(31, 41, 55, 0.2)";
    ctx.lineWidth = 0.75;
    if (doc.pattern === "dots") {
      for (let y = STEP; y < doc.h; y += STEP) for (let x = STEP; x < doc.w; x += STEP) ctx.fillRect(x - 0.9, y - 0.9, 1.8, 1.8);
      return;
    }
    ctx.beginPath();
    for (let y = STEP; y < doc.h; y += STEP) ctx.moveTo(0, y), ctx.lineTo(doc.w, y);
    if (doc.pattern === "grid") for (let x = STEP; x < doc.w; x += STEP) ctx.moveTo(x, 0), ctx.lineTo(x, doc.h);
    ctx.stroke();
  }

  //: The paper, its pattern and the picture. Fill asks for the page without its pattern, or every square of a grid would
  //: be a wall to it.
  function paint(ctx, doc, pattern = true) {
    ctx.clearRect(0, 0, doc.w, doc.h);
    if (doc.paper !== "none") {
      ctx.fillStyle = doc.paper;
      ctx.fillRect(0, 0, doc.w, doc.h);
    }
    if (pattern && doc.pattern !== "plain") ruled(ctx, doc);
    if (!doc.under) return;
    const b = parts.ink.underBox(doc);
    ctx.drawImage(doc.under, b.x, b.y, b.w, b.h);
  }

  // The panel

  const choice = (kind, id, label, ...look) => h("button", { type: "button", class: "ghost sp-choice", "data-kind": kind, "data-value": id, "aria-pressed": "false", onclick: () => choose(kind, id) }, ...look, h("span", {}, label));

  function buildPanel() {
    const shape = (s) => {
      const el = h("span", { class: "sp-shape", "aria-hidden": "true" });
      const k = 22 / Math.max(s.w, s.h);
      el.style.width = `${s.w * k}px`;
      el.style.height = `${s.h * k}px`;
      return el;
    };
    const paper = ([id]) => {
      const el = h("span", { class: `sp-dot${id === "none" ? " sp-dot-clear" : ""}`, "aria-hidden": "true" });
      if (id !== "none") el.style.background = id;
      return el;
    };
    const row = (name, items) => h("div", { class: "sp-pop-part", role: "group", "aria-label": name }, h("p", { class: "sp-pop-name" }, name), h("div", { class: "sp-choices", "data-rove": "" }, items));
    const any = h("input", { type: "color", "data-sp": "paper", "aria-label": "Any paper colour", oninput: (e) => live(e.target.value), onchange: () => settle() });
    const image = h("input", { type: "file", accept: "image/png, image/jpeg, image/gif, image/webp", class: "sp-hidden", "data-sp": "image", "aria-label": "Choose a picture to draw over", onchange: picked });
    const under = h("button", { type: "button", class: "ghost sp-word-btn", onclick: () => (S.doc.under ? P.change({ under: null }) : image.click()) }, icon("image"), h("span", {}, ""));
    const panel = h("div", { class: "sp-pop sp-page", id: "sp-page", role: "dialog", "aria-label": "The page", "data-sp": "page-panel" },
      row("Size", SIZES.map((s) => choice("size", s.id, s.label, shape(s)))),
      row("Pattern", PATTERNS.map(([id, label]) => choice("pattern", id, label, h("span", { class: `sp-shape sp-shape-${id}`, "aria-hidden": "true" })))),
      row("Paper", [...PAPERS.map((p) => choice("paper", p[0], p[1], paper(p))), h("label", { class: "ghost sp-choice sp-any" }, any, h("span", {}, "Any"))]),
      h("div", { class: "sp-pop-part" }, h("p", { class: "sp-pop-name" }, "Under the ink"), under, image));
    part = { panel, any, under };
    return panel;
  }

  function buildButton() {
    return h("button", { type: "button", class: "ghost sp-word-btn sp-page-btn", "data-sp": "page", title: "Page size, pattern and paper", "aria-haspopup": "dialog", "aria-expanded": "false", onclick: () => P.pop.toggle(S.el.page, part.panel) },
      icon("file-dashed"), h("span", { class: "sp-page-word" }, ""));
  }

  function choose(kind, id) {
    const size = SIZES.find((s) => s.id === id);
    if (kind === "size") P.change(resized(S.doc, size.w, size.h));
    else P.change({ [kind]: id });
    S.host.prefs.set(kind === "size" ? "page" : kind, id);
  }

  //: A colour dragged through the browser's own picker shows as it goes and is one step to Undo when it settles.
  function live(colour) {
    S.paperWas ||= S.doc;
    S.doc = { ...S.doc, paper: colour };
    P.render();
  }

  function settle() {
    const { paper } = S.doc;
    if (S.paperWas) S.doc = S.paperWas;
    S.paperWas = null;
    P.change({ paper });
    S.host.prefs.set("paper", paper);
  }

  function picked(e) {
    const file = e.target.files[0];
    e.target.value = "";
    if (file) P.setImage(file);
  }

  //: The button and the panel from the page.
  function show() {
    const { doc } = S;
    const size = sizeOf(doc);
    S.el.page.lastChild.textContent = size?.label || `${doc.w} × ${doc.h}`;
    S.el.page.setAttribute("aria-label", `Page: ${size?.label || "its own size"}, ${doc.w} by ${doc.h}`);
    const now = { size: size?.id, pattern: doc.pattern, paper: doc.paper };
    for (const b of part.panel.querySelectorAll(".sp-choice[data-kind]")) {
      const on = now[b.dataset.kind] === b.dataset.value;
      b.classList.toggle("active", on);
      b.setAttribute("aria-pressed", String(on));
    }
    const own = !PAPERS.some(([id]) => id === doc.paper);
    part.any.parentElement.classList.toggle("active", own);
    part.any.value = doc.paper === "none" ? "#ffffff" : doc.paper;
    part.under.lastChild.textContent = doc.under ? "Remove the picture" : "Choose a picture";
    S.el.stage.classList.toggle("sp-clear", doc.paper === "none");
  }

  //: The page a sketch starts on: the size, pattern and paper last chosen. Until one is chosen, it stands up where the
  //: window does (a phone, a tablet held upright).
  function fresh(width, height) {
    const p = S.host.prefs;
    const size = SIZES.find((s) => s.id === p.get("page", null)) || SIZES.find((s) => s.w === pageFor(width, height)[0]);
    const paper = p.get("paper", "#ffffff");
    const pattern = PATTERNS.some(([id]) => id === p.get("pattern", "plain")) ? p.get("pattern", "plain") : "plain";
    return { w: size.w, h: size.h, paper: paper === "none" ? paper : parts.tint.read(paper) || "#ffffff", pattern, under: null, ops: [] };
  }

  parts.page = function sketchPage(pad) {
    P = pad;
    ({ S, h, icon } = pad);
    return { paint, buildPanel, buildButton, show, fresh };
  };
})();
