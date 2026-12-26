// sketch-colour.js: the quick sketch's colours, and the size and style beside them (the owner, 2026-12-22: "can new
// custom colours be better shown in the quick sketck??"). Two wells, the palette, "Yours" and the one picker that adds
// to it.
//
// A colour of your own used to be a bigger circle afloat between the palette's rows, beside a dropper and a bare plus that
// both looked like the way to add one. Now it is the palette's twin: the same size, after it, newest first, eight kept.
// Only the colours there are get drawn (the empty rings ran under the palette on a narrower bar); the list keeps the empty
// place, so Undo puts a removed colour back where it was. There is one way to add: the round + opens the picker, and the
// dropper is a button inside it. On the strip the palette and yours are one row that scrolls sideways when it is short.
//
// `SketchParts.colour(P)` is called by sketch-pad.js as it builds; `SketchParts.tint` is the arithmetic, and node runs it
// (tests/test_sketch_redesign_1222.py).

(() => {
  "use strict";
  const parts = (window.SketchParts = window.SketchParts || {});
  const PLACES = 8;
  const PALETTE = [
    ["#1f2430", "Ink"], ["#6b7280", "Grey"], ["#ffffff", "White"], ["#ef4444", "Red"],
    ["#f97316", "Orange"], ["#eab308", "Yellow"], ["#22c55e", "Green"], ["#14b8a6", "Teal"],
    ["#3b82f6", "Blue"], ["#6366f1", "Indigo"], ["#a855f7", "Purple"], ["#ec4899", "Pink"],
  ];
  const NAMES = new Map(PALETTE);

  // --- Arithmetic -------------------------------------------------------------------------

  const hex = (r, g, b) => `#${[r, g, b].map((v) => Math.round(v).toString(16).padStart(2, "0")).join("")}`;

  function rgb(colour) {
    const n = parseInt(colour.slice(1), 16);
    return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
  }

  //: What a person types for a colour, as `#rrggbb`: with or without the hash, three digits or six. Null for anything else.
  function read(text) {
    const typed = String(text ?? "").trim().replace(/^#/, "").toLowerCase();
    if (/^[0-9a-f]{3}$/.test(typed)) return `#${[...typed].map((c) => c + c).join("")}`;
    return /^[0-9a-f]{6}$/.test(typed) ? `#${typed}` : null;
  }

  //: Relative luminance of a `#rrggbb` or `rgb(...)` string, 0 to 1.
  function luma(colour) {
    const text = String(colour).trim();
    //: Computed colours come back as `rgb(...)` or `color(srgb r g b)` (0 to 1).
    const nums = (text.match(/[\d.]+/g) || [0, 0, 0]).slice(0, 3).map(Number);
    const channels = text.startsWith("#") ? rgb(text) : text.startsWith("color(") ? nums.map((v) => v * 255) : nums;
    const [r, g, b] = channels.map((v) => ((v /= 255) <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4));
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
  }

  // --- The eight places -------------------------------------------------------------------

  //: A new colour goes first and the rest step along only as far as the first empty place; with none empty the oldest goes.
  function placed(places, colour) {
    const next = [...places];
    const gap = next.indexOf(null);
    next.splice(gap < 0 ? next.length - 1 : gap, 1);
    return [colour, ...next];
  }

  function restored(saved) {
    const kept = (Array.isArray(saved) ? saved : []).map(read).filter(Boolean).slice(0, PLACES);
    return [...kept, ...Array(PLACES - kept.length).fill(null)];
  }

  parts.tint = { PLACES, PALETTE, hex, rgb, read, luma, placed, restored };

  // --- On the page --------------------------------------------------------------------------

  //: The pad this file is part of, and what it builds with: one pad stands at a time (sketch-pad.js), so its parts are
  //: this file's own functions.
  let P = null;
  let { S, h, icon, iconButton } = {};
  const words = { ink: "Ink", fill: "Fill" };
  let part = {};

  const current = () => S[S.well].toLowerCase();

  // The wells

  function well(which, tells) {
    return h("button", { type: "button", class: `ghost sp-well sp-well-${which}`, "data-sp": `well-${which}`, title: `${words[which]} colour: ${tells}`, "aria-label": `${words[which]} colour`, "aria-pressed": "false", onclick: () => setWell(which) },
      h("span", { class: "sp-dot" }), h("span", { class: "sp-well-word" }, words[which]));
  }

  //: The two wells and the swap stay on the strip at every width; on a narrow one the rest folds under "Colours, size
  //: and style" (sketch-pad.js `arrange`).
  function buildWells() {
    return h("div", { class: "sp-group sp-wells", role: "group", "aria-label": "What a colour sets", "data-sp": "wells", "data-rove": "" },
      well("ink", "lines, text and Fill"), well("fill", "the inside of shapes"),
      iconButton("arrows-left-right", "Swap ink and fill", swap, { key: "X", extra: "sp-swap", data: { sp: "swap" } }));
  }

  function setWell(which) {
    S.well = which;
    paint();
  }

  function set(colour) {
    S[S.well] = colour;
    if (S.well === "ink") P.inked(colour);
    paint();
  }

  function swap() {
    [S.ink, S.fill] = [S.fill, S.ink];
    P.inked(S.ink);
    paint();
  }

  // The palette and Yours

  function swatch(colour, name, title = name) {
    const chip = h("span", { class: "sp-dot" }, icon("check"));
    chip.style.background = colour;
    chip.classList.toggle("sp-dot-light", luma(colour) > 0.4);
    return h("button", { type: "button", class: "sp-swatch", title, "aria-label": name, "aria-pressed": "false", "data-colour": colour, onclick: () => set(colour) }, chip);
  }

  function buildPalette() {
    const row = h("div", { class: "sp-colour-row edge-fade scroll-row", "data-sp": "colour-row" },
      h("div", { class: "sp-group sp-palette", role: "group", "aria-label": "Palette", "data-sp": "palette", "data-rove": "" }, PALETTE.map(([colour, name]) => swatch(colour, name))),
      h("div", { class: "sp-group sp-yours", role: "group", "aria-labelledby": "sp-yours-name", "data-rove": "" },
        h("span", { class: "sp-group-name", id: "sp-yours-name" }, "Yours"),
        h("span", { class: "sp-places", "data-sp": "places", onkeydown: placeKey, oncontextmenu: placeMenu })));
    return h("div", { class: "sp-colours", "data-sp": "colours" }, row,
      h("button", { type: "button", class: "ghost sp-add", "data-sp": "add", title: "Add a colour of your own", "aria-label": "Add a colour of your own", "aria-haspopup": "dialog", "aria-expanded": "false", onclick: openPicker },
        h("span", { class: "sp-dot", "aria-hidden": "true" }, icon("plus"))));
  }

  //: The colour that is on is never left scrolled out of the row (the palette's last ones, on a narrow bar).
  function reveal() {
    const row = S.el.colourRow;
    if (!row || row.scrollWidth <= row.clientWidth) return;
    const on = row.querySelector(".sp-swatch.active");
    if (!on) return;
    const [r, o] = [row.getBoundingClientRect(), on.getBoundingClientRect()];
    //: Clear of the arrow and the fade at whichever end has more behind it; the browser holds the ends themselves.
    const room = o.width * 1.5;
    if (o.left - room < r.left) row.scrollLeft -= r.left - o.left + room;
    else if (o.right + room > r.right) row.scrollLeft += o.right + room - r.right;
  }

  // The size and the style

  //: The size and how a shape is drawn. The three styles are drawn glyphs of a box: an edge, both, a solid.
  function buildStroke() {
    const size = h("label", { class: "sp-size", title: "Size ([ and ])", "data-sp": "size-field" },
      h("span", { class: "sp-visually-hidden", "data-sp": "size-label" }, "Size"),
      h("input", { type: "range", min: "1", max: "48", value: String(S.size), "data-sp": "size", "aria-keyshortcuts": "[ ]", oninput: (e) => P.setSize(Number(e.target.value)) }),
      h("output", { class: "sp-size-value", "data-sp": "size-value" }, String(S.size)));
    const mode = (id, label) => {
      const b = iconButton("square", label, () => P.setMode(id), { extra: "sp-mode", data: { mode: id } });
      b.replaceChildren(h("span", { class: "sp-style-mark", "aria-hidden": "true" }));
      return b;
    };
    const modes = h("div", { class: "sp-group sp-modes", role: "group", "aria-label": "Shape style", "data-rove": "" },
      mode("outline", "Outline only"), mode("both", "Outline and fill"), mode("fill", "Fill only"));
    return [size, modes];
  }

  function paintYours() {
    S.el.places.replaceChildren(...S.yours.filter(Boolean).map((colour) =>
      h("span", { class: "sp-place" }, swatch(colour, colour, `${colour}, one of yours (Delete removes it)`),
        //: Out of the arrows' way: Delete on the colour and its menu are the keys to the same thing.
        h("button", { type: "button", class: "sp-unpick", tabindex: "-1", title: "Remove", "aria-label": `Remove ${colour}`, onclick: () => forget(colour) }, icon("x")))));
    paint();
    P.rove();
  }

  //: Everything that shows a colour, from the state.
  function paint() {
    for (const which of ["ink", "fill"]) {
      const el = which === "ink" ? S.el.wellInk : S.el.wellFill;
      el.firstChild.style.background = S[which];
      el.classList.toggle("active", S.well === which);
      el.setAttribute("aria-pressed", String(S.well === which));
      el.setAttribute("aria-label", `${words[which]} colour, ${NAMES.get(S[which].toLowerCase()) || S[which]}`);
    }
    const now = current();
    for (const b of S.root.querySelectorAll(".sp-swatch")) {
      const on = b.dataset.colour === now;
      b.classList.toggle("active", on);
      b.setAttribute("aria-pressed", String(on));
    }
    S.host.prefs.set("colours", { ink: S.ink, fill: S.fill });
    paintAdd();
    reveal();
  }

  function keep(places) {
    S.yours = places;
    S.host.prefs.set("recent", places.filter(Boolean));
    paintYours();
  }

  function add(colour) {
    if (NAMES.has(colour)) return P.say(`${NAMES.get(colour)} is already in the palette.`);
    if (S.yours.includes(colour)) return P.say(`${colour} is already one of yours.`);
    keep(placed(S.yours, colour));
    return P.say(`Added ${colour} to yours.`);
  }

  //: Its place stays empty in the list, and Undo puts it back there. The place is taken by then only when a
  //: colour was added in between, and then it goes first, as a new one does.
  function forget(colour) {
    const at = S.yours.indexOf(colour);
    if (at < 0) return;
    keep(S.yours.map((c) => (c === colour ? null : c)));
    const restore = () => {
      if (S.yours.includes(colour)) return;
      keep(S.yours[at] ? placed(S.yours, colour) : S.yours.map((c, i) => (i === at ? colour : c)));
    };
    if (S.host.toastAction) S.host.toastAction(`Removed ${colour} from your colours.`, "Undo", restore);
    else P.say(`Removed ${colour}. Add puts it back.`);
  }

  const colourAt = (e) => e.target.closest?.(".sp-place")?.querySelector(".sp-swatch")?.dataset.colour;

  function placeKey(e) {
    const colour = colourAt(e);
    if (!colour || (e.key !== "Delete" && e.key !== "Backspace")) return;
    e.preventDefault();
    e.stopPropagation();
    const at = S.yours.slice(0, S.yours.indexOf(colour)).filter(Boolean).length;
    forget(colour);
    const left = S.el.places.querySelectorAll(".sp-swatch");
    (left[at] || left[at - 1] || S.el.add).focus();
  }

  function placeMenu(e) {
    const colour = colourAt(e);
    if (!colour || !S.host.contextMenu) return;
    e.preventDefault();
    const use = (which) => () => {
      S.well = which;
      set(colour);
    };
    const from = e.target.closest(".sp-place").querySelector(".sp-swatch");
    const r = from.getBoundingClientRect();
    //: The keyboard's menu key reports no place of its own: the menu then hangs from the colour.
    const [x, y] = e.clientX || e.clientY ? [e.clientX, e.clientY] : [r.left, r.bottom];
    S.host.contextMenu([
      { label: "Use as the ink", run: use("ink") },
      { label: "Use as the fill", run: use("fill") },
      { label: "Remove from yours", danger: true, run: () => forget(colour) },
    ], `Colour ${colour}`, x, y, from);
  }

  // The picker: the app's own (colour-picker.js), with the pad's two rows under it.

  async function openPicker() {
    if (!(await ensureModule("colourPicker"))) return;
    const keepIt = h("button", { type: "button", class: "ghost small sp-keep", onclick: keepOrForget });
    part.keepIt = keepIt;
    paintAdd();
    const fromThePage = h("button", { type: "button", class: "ghost small sp-from-page", onclick: fromPage }, icon("eyedropper"), "Pick from the page");
    const picker = await ColourPicker.open(S.el.add, {
      title: `${words[S.well]} colour`,
      value: current(),
      //: Every change shows at once in the well that is on, so the colour is judged on the page and not in the box.
      onInput: set,
      onChange: set,
      extras: { tools: [fromThePage], bottom: [keepIt] },
    });
    //: Enter in the hex box keeps the colour in yours too, as it always has.
    picker?.menu.querySelector(".colour-hex input")?.addEventListener("keyup", (e) => {
      if (e.key === "Enter" && e.target.getAttribute("aria-invalid") !== "true") add(current());
    });
  }

  //: One button that says what it will do with the colour as it stands.
  function paintAdd() {
    if (!part.keepIt) return;
    const known = NAMES.get(current());
    part.keepIt.textContent = known ? `${known} is in the palette` : S.yours.includes(current()) ? "Remove from yours" : "Add to yours";
    part.keepIt.setAttribute("aria-disabled", String(Boolean(known)));
  }

  function keepOrForget() {
    if (S.yours.includes(current())) forget(current());
    else add(current());
    paintAdd();
  }

  //: The dropper, for this one colour: what it picks goes straight into yours.
  function fromPage() {
    closeActionMenus();
    P.setTool("picker");
    S.keepPicked = true;
    P.say("Press the page where the colour is.");
  }

  function picked(colour) {
    set(colour);
    if (S.keepPicked) add(colour);
    else P.say(`Picked ${NAMES.get(colour) || colour}.`);
    S.keepPicked = false;
  }

  parts.colour = function sketchColour(pad) {
    P = pad;
    ({ S, h, icon, iconButton } = pad);
    return { buildWells, buildPalette, buildStroke, paintYours, paint, reveal, set, setWell, swap, picked };
  };
})();
