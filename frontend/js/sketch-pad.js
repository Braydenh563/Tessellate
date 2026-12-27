// sketch-pad.js: Quick sketch, a small paint pad (INBOX 1352, the owner 2026-10-26: "prioritise the quick sketch
// improvements, redesign and extension ... I want to copy it to a separate repo"; again 2026-12-22: "can the quick
// sketch feature be enhanced and redesigned somewhat and expanded a bit??"). Loaded on the first `openSketch` (media.js).
//
// **Self-contained on purpose.** Everything the pad needs from the app goes through the one `host` object handed to
// `SketchPad.open` (sketch-host.js in the app); `SKETCH_HOST_DEFAULTS` below is what it falls back to with no app, so
// `tools/sketch-standalone/` runs it on a page of its own. It builds its own markup into the element it is given and reads
// nothing global but `window`, `document` and the host.
//
// The page is a list of marks (sketch-ink.js), `S.doc`: { w, h, paper, pattern, under, ops }. It is never changed in place:
// `change` puts a new one in its stead and keeps the old for Undo, and `render` paints what differs. This file is the
// window, the tools and the history; sketch-colour.js is the colours, sketch-page.js the page, sketch-select.js whatever is
// taken hold of. Each is handed the same small object, `P`.
//
// The tools are the ones every paint program teaches: a shape is drawn corner to corner, Alt draws it from its centre, Shift
// makes it square or round and snaps a line to 45 degrees; one letter picks each tool and every tooltip says which.

(() => {
  "use strict";
  const parts = window.SketchParts;
  const { ink } = parts;
  const { RES } = ink;

  //: What the pad asks of the page it lives in. Each member is optional; a
  //: missing one takes the value here, which is enough to run with no app.
  const SKETCH_HOST_DEFAULTS = {
    title: "Quick sketch",
    //: async (blob, caption) => void. Null hides Save as note.
    save: null,
    //: What the save button and the caption say, when the host files the
    //: picture somewhere other than a new note (the capture card adds it to
    //: the note being written).
    saveLabel: "Save as note",
    saveTitle: "Save as a new note",
    //: Null leaves the caption out, for a picture that already has one.
    captionHint: "Write a caption, or a whole note",
    //: (message, isError) => void. Null leaves the status line to say it.
    toast: null,
    //: (message, label, run) => void: a notice with one button. Null leaves
    //: the status line to say it, without the button.
    toastAction: null,
    //: ({ write }) => stop: the app's one resize phase (prefs.js). With none, the pad's own watch on the page does.
    onResize: null,
    //: (message, { confirmLabel, cancelLabel }) => Promise<boolean>.
    confirm: async (message) => window.confirm(message),
    //: { get(key, fallback), set(key, value) }. With none the settings last
    //: the visit: storage is the page's to choose (the app's `prefs`, the
    //: standalone page's localStorage in its boot.js), never the pad's.
    prefs: {
      memo: new Map(),
      get(key, fallback) {
        return this.memo.has(key) ? this.memo.get(key) : fallback;
      },
      set(key, value) {
        this.memo.set(key, value);
      },
    },
    //: The app hands over its own table (HIGHLIGHTER_STYLE, media.js), so the
    //: pad and the whiteboard keep one answer to "what is a highlighter".
    highlighter: { alpha: 0.4, widthMultiplier: 4, minWidth: 12, maxWidth: 24, blendOnLight: "multiply" },
    //: (items, label) => element. Null builds the pad's own small menu.
    menu: null,
    //: (items, label, x, y, returnFocus) => void: a menu at a point. Null leaves the browser's own.
    contextMenu: null,
    //: Rows of the host's for the ⋯ menu: { label, run(sketch) }, `sketch` what `sketch()` below gives.
    more: [],
    //: (button, panel) => void. Null toggles the panel on a press.
    wireHelp: null,
    //: (row) => void: the fade and end arrows of a row that scrolls sideways. Null leaves the plain scroller.
    scrollRow: null,
    singleKeys: () => true,
    //: { keep(text | null), take() => Promise<text | null> }: where the unsaved page waits, so a reload does not lose
    //: it. Null keeps it in the window alone; a null `take` never opens on one.
    hold: null,
    //: Called once the pad has agreed to close (nothing unsaved, or confirmed).
    close: null,
  };

  //: The page can be stepped back this far, and by no more than this many bytes of pictures (a fill is one).
  const UNDO_DEPTH = 100;
  const UNDO_BYTES = 160e6;
  const ZOOMS = [0.25, 0.33, 0.5, 0.67, 0.75, 1, 1.25, 1.5, 2, 3, 4];
  //: A pencil or brush held still this long at the end of a stroke tidies it into the shape it was meant to be.
  const HOLD_MS = 550;
  //: Where the strip folds its colours, size and style into one panel, and where the pad is a phone's (sketch-pad.css).
  const media = (query) => (typeof window.matchMedia === "function" ? window.matchMedia(query) : null);
  const FOLD = media("(max-width: 979.98px), (pointer: coarse) and (max-width: 1099.98px)");
  const PHONE = media("(max-width: 599.98px)");
  //: The tools' columns, a choice kept with the pad's other ones; "auto" is two when one does not fit the height.
  const TOOL_COLS = [["auto", "automatic"], ["1", "one"], ["2", "two"]];

  //: One row per tool: its key, its name, its icon, its help line, and
  //: whether a press paints from the pointer (`brush`) or draws a shape.
  const TOOLS = [
    { id: "select", key: "S", label: "Select", icon: "selection", group: "pick", tip: "press a mark or drag a box, then drag it, or a corner to resize; Delete removes it" },
    { id: "picker", key: "I", label: "Dropper", icon: "eyedropper", group: "pick", tip: "takes the colour under the pointer; Alt does it with any brush" },
    { id: "pencil", key: "P", label: "Pencil", icon: "pencil-simple", group: "draw", brush: true, tip: "hard edge; Shift draws a straight line, holding still at the end tidies the shape" },
    { id: "brush", key: "B", label: "Brush", icon: "paint-brush", group: "draw", brush: true, tip: "soft, smoothed stroke; a pen's pressure sets the width" },
    { id: "highlighter", key: "H", label: "Highlighter", icon: "highlighter", group: "draw", brush: true, tip: "one see-through band" },
    { id: "eraser", key: "E", label: "Eraser", icon: "eraser", group: "draw", brush: true, tip: "rubs out ink, never the paper or the picture under it" },
    { id: "line", key: "L", label: "Line", icon: "line-segment", group: "shape", tip: "Shift snaps to 45 degrees, Alt draws from the middle" },
    { id: "arrow", key: "A", label: "Arrow", icon: "arrow-up-right", group: "shape", tip: "Shift snaps to 45 degrees" },
    { id: "rect", key: "R", label: "Rectangle", icon: "square", group: "shape", tip: "Shift for a square, Alt from the centre" },
    { id: "ellipse", key: "O", label: "Ellipse", icon: "circle", group: "shape", tip: "Shift for a circle, Alt from the centre" },
    { id: "polygon", key: "G", label: "Polygon", icon: "polygon", group: "shape", tip: "click each corner; double-click, Enter or the first corner closes it" },
    { id: "fill", key: "F", label: "Fill", icon: "paint-bucket", group: "shape", tip: "fills the area under the pointer with the ink colour" },
    { id: "text", key: "T", label: "Text", icon: "text-t", group: "add", tip: "click and type, or click some text to change it; Enter places it, Shift+Enter a new line" },
    { id: "picture", key: "M", label: "Picture", icon: "image", group: "add", tip: "puts a picture on the page; paste or drop one in as well" },
  ];
  const TOOL_BY_ID = new Map(TOOLS.map((t) => [t.id, t]));

  // --- State ------------------------------------------------------------------

  const S = {
    host: SKETCH_HOST_DEFAULTS,
    root: null,
    el: {},
    doc: { w: 960, h: 600, paper: "#ffffff", pattern: "plain", under: null, ops: [] },
    //: What the canvases show: the page they were sized and papered for, and the marks painted on the ink.
    shown: { doc: null, ops: null },
    tool: "pencil",
    lastTool: "pencil",
    ink: "#1f2430",
    fill: "#3b82f6",
    well: "ink",
    yours: [],
    toolCols: "auto",
    //: The pad width under which the strip folds because it does not fit; 0 while it does.
    tight: 0,
    size: 4,
    mode: "outline",
    zoom: 1,
    fitted: true,
    undo: [],
    redo: [],
    drag: null,
    poly: null,
    sel: null,
    text: null,
    dirty: false,
    open: false,
    rect: null,
    statusFrame: 0,
    status: { pos: "", size: "" },
  };

  // --- Markup -------------------------------------------------------------------

  //: An element from a tag, its attributes and its children. `on*` keys are
  //: listeners; everything else is an attribute. No innerHTML anywhere: the
  //: pad builds every node, so a caption or a colour cannot become markup.
  function h(tag, attrs = {}, ...children) {
    const el = document.createElement(tag);
    for (const [key, value] of Object.entries(attrs)) {
      if (value === null || value === undefined || value === false) continue;
      if (key.startsWith("on")) el.addEventListener(key.slice(2), value);
      else el.setAttribute(key, value === true ? "" : String(value));
    }
    for (const child of children.flat()) if (child !== null && child !== undefined) el.append(child);
    return el;
  }

  function icon(name) {
    return h("i", { class: `ph ph-${name}`, "aria-hidden": "true" });
  }

  //: A square icon button of the app's ghost recipe, its name and key in the
  //: tooltip as every other tool in the app has them.
  //: A tooltip says the name, the key, and for a tool what its modifiers do,
  //: so nothing has to be learned from the help panel first.
  function iconButton(name, label, onclick, { key = "", tip = "", extra = "", data = {} } = {}) {
    const title = (key ? `${label} (${key})` : label) + (tip ? `: ${tip}` : "");
    const attrs = { type: "button", class: `ghost icon-button sp-btn ${extra}`.trim(), title, "aria-label": label, onclick };
    if (key) attrs["aria-keyshortcuts"] = key;
    for (const [k, v] of Object.entries(data)) attrs[`data-${k}`] = v;
    return h("button", attrs, icon(name));
  }

  function wordButton(name, word, onclick, attrs = {}) {
    return h("button", { type: "button", class: "ghost sp-word-btn", onclick, ...attrs }, icon(name), h("span", {}, word));
  }

  function buildHead() {
    const help = buildHelp();
    return h("div", { class: "dialog-head sp-head", "data-sp": "head" },
      h("h2", { class: "dialog-head-title sp-title" }, icon("palette"), ` ${S.host.title}`),
      h("span", { class: "dialog-head-actions sp-head-actions", "data-sp": "head-actions" },
        help.button,
        h("button", { type: "button", class: "icon-only ghost small dialog-head-btn sp-btn", "data-sp": "close", title: "Close (Esc)", "aria-label": "Close", onclick: () => requestClose() }, icon("x"))),
      help.panel);
  }

  function buildHelp() {
    const button = h("button", {
      type: "button", class: "icon-only ghost small graph-help-toggle sp-btn", "data-sp": "help-toggle",
      "data-help-for": "sketch-help", "aria-controls": "sketch-help", "aria-expanded": "false",
      title: "About the sketch pad", "aria-label": "About the sketch pad",
    }, icon("question"));
    const panel = helpCard("sketch-help", "About the sketch pad", "Draw something quickly and add it to a note.", [
      ["Pick a tool", "Press it on the left. Point at one for its key."],
      ["Colours", "One for lines, one for the inside of shapes."],
      ["Straight lines", "Hold Shift while you draw."],
      ["On a picture", "Add one under More."],
    ], "quick-sketch#Tools");
    panel.classList.add("sp-help");
    return { button, panel };
  }

  function buildTools() {
    const rail = h("div", { class: "sp-rail", role: "toolbar", "aria-label": "Tools", "aria-orientation": "vertical", "data-sp": "rail", "data-rove": "" });
    let group = null;
    let groupName = "";
    for (const tool of TOOLS) {
      if (tool.group !== groupName) {
        groupName = tool.group;
        group = h("div", { class: "sp-rail-group", role: "group" });
        rail.append(group);
      }
      group.append(iconButton(tool.icon, tool.label, () => setTool(tool.id), { key: tool.key, tip: tool.tip, extra: "sp-tool", data: { tool: tool.id } }));
    }
    return rail;
  }

  //: Clear is the bin and Download the foot's button: the menu holds only what has no button of its own.
  function buildActions() {
    const items = [
      { label: "Copy as a picture", run: copyPicture },
      ...S.host.more.map((item) => ({ ...item, run: () => item.run(sketch()) })),
      ...TOOL_COLS.map(([id, word]) => ({ label: `Tool columns: ${word}`, group: "cols", radio: true, data: { spCols: id }, run: () => setToolCols(id) })),
    ].map((item) => ({ ...item, title: item.label }));
    const menu = S.host.menu ? S.host.menu(items, "More for this sketch") : fallbackMenu(items);
    return h("div", { class: "dock-actions sp-group sp-actions", role: "group", "aria-label": "The sketch", "data-rove": "" },
      iconButton("sliders-horizontal", "Colours, size and style", () => pop.toggle(S.el.styleToggle, S.el.style), { extra: "sp-style-toggle", data: { sp: "style-toggle" } }),
      iconButton("arrow-counter-clockwise", "Undo", undo, { key: "Ctrl+Z", data: { sp: "undo" } }),
      iconButton("arrow-clockwise", "Redo", redo, { key: "Ctrl+Shift+Z", data: { sp: "redo" } }),
      iconButton("trash", "Clear the ink", clearInk, { data: { sp: "clear" } }),
      menu);
  }

  //: The menu is built once and may be moved to the body while open, so its rows are kept by reference.
  function showToolCols() {
    for (const row of S.colRows || []) {
      row.setAttribute("aria-checked", String(row.dataset.spCols === S.toolCols));
      row.hidden = S.root.classList.contains("sp-phone");
    }
  }

  function setToolCols(id) {
    S.toolCols = id;
    S.host.prefs.set("tools", id);
    showToolCols();
    fitRail();
  }

  //: One column, unless two are asked for or one does not fit the height; a rail that still does not fit scrolls down
  //: only, with room kept for the bar so it never scrolls sideways. A phone's tools are rows under the page.
  function fitRail() {
    const { rail } = S.el;
    if (!rail) return;
    rail.classList.remove("sp-two", "sp-rail-scroll");
    if (S.root.classList.contains("sp-phone")) return;
    const over = () => rail.scrollHeight > rail.clientHeight + 1;
    if (S.toolCols === "2" || (S.toolCols === "auto" && over())) rail.classList.add("sp-two");
    rail.classList.toggle("sp-rail-scroll", over());
  }

  //: The strip is one line at every width. The colour row gives way first; a pad too narrow for the rest (the window, or
  //: the panel dragged in) folds colours, size and style into their panel, and a narrower one drops the wells' words.
  function fitStrip() {
    const width = S.root.clientWidth;
    if (!width) return;
    const { bar } = S.el;
    const over = () => bar.scrollWidth > bar.clientWidth + 1;
    //: Measured with the wells' words on: whether it folds does not depend on a fold already made.
    bar.classList.remove("sp-bare");
    if (S.tight && width >= S.tight) {
      S.tight = 0;
      arrange();
    }
    if (!S.root.classList.contains("sp-fold") && over()) {
      S.tight = width + bar.scrollWidth - bar.clientWidth;
      arrange();
    }
    bar.classList.toggle("sp-bare", over());
    colour.reveal();
  }

  //: After a resize, outside the watch's own callback: both change the page's room, which it watches.
  function fitChrome() {
    if (!S.open) return;
    fitStrip();
    fitRail();
  }

  //: The menu the pad draws when the page gives it none: a button, a list,
  //: Escape and an outside press close it.
  function fallbackMenu(items) {
    const list = h("div", { class: "sp-menu hidden", role: "menu" },
      items.map((item) => h("button", { type: "button", role: item.radio ? "menuitemradio" : "menuitem", class: `sp-menu-row${item.danger ? " danger" : ""}`, "data-sp-cols": item.data?.spCols, onclick: () => { list.classList.add("hidden"); item.run(); } }, item.label)));
    const opener = iconButton("dots-three", "More for this sketch", () => {
      list.classList.toggle("hidden");
      opener.setAttribute("aria-expanded", String(!list.classList.contains("hidden")));
      if (list.classList.contains("hidden")) return;
      clampMenu(list);
      list.querySelector("button")?.focus();
    });
    opener.setAttribute("aria-haspopup", "menu");
    opener.setAttribute("aria-expanded", "false");
    document.addEventListener("pointerdown", (e) => {
      if (!e.target.closest?.(".sp-menu-wrap")) list.classList.add("hidden");
    });
    list.addEventListener("keydown", (e) => {
      const rows = [...list.querySelectorAll("button")];
      const at = rows.indexOf(document.activeElement);
      const to = { ArrowDown: at + 1, ArrowUp: at - 1, Home: 0, End: rows.length - 1 }[e.key];
      if (to !== undefined) {
        e.preventDefault();
        e.stopPropagation();
        rows[(to + rows.length) % rows.length].focus();
        return;
      }
      if (e.key !== "Escape") return;
      e.stopPropagation();
      list.classList.add("hidden");
      opener.setAttribute("aria-expanded", "false");
      opener.focus();
    });
    return h("span", { class: "sp-menu-wrap" }, opener, list);
  }

  //: Right-aligned to its button, then moved back inside the window: on a
  //: phone the button is not at the right edge and the menu ran 7px off
  //: the left.
  function clampMenu(list) {
    list.style.transform = "";
    const r = list.getBoundingClientRect();
    const gutter = 8;
    const dx = r.left < gutter ? gutter - r.left : Math.min(0, window.innerWidth - gutter - r.right);
    if (dx) list.style.transform = `translateX(${Math.round(dx)}px)`;
  }

  function buildStage() {
    const layer = (name, attrs) => h("canvas", { class: name, ...attrs });
    const paper = layer("sp-layer sp-paper", { "data-sp": "paper-canvas", "aria-hidden": "true" });
    const inkLayer = layer("sp-layer sp-ink", { "data-sp": "ink-canvas", role: "img", "aria-label": "Drawing area, the page you sketch on" });
    const preview = layer("sp-layer sp-preview", { "data-sp": "preview", "aria-hidden": "true" });
    const ring = h("div", { class: "sp-ring hidden", "data-sp": "ring", "aria-hidden": "true" });
    const stage = h("div", { class: "sp-stage", "data-sp": "stage" }, paper, inkLayer, preview, ring);
    for (const [type, fn] of [["pointerdown", onDown], ["pointermove", onMove], ["pointerup", onUp], ["pointercancel", onCancelPointer], ["pointerleave", onLeave], ["dblclick", onDouble]]) {
      stage.addEventListener(type, fn);
    }
    //: A Tab stop, so a zoomed page scrolls from the keyboard, and where the
    //: focus starts: on the page, not on a tool a Space would press.
    return h("div", { class: "sp-viewport", "data-sp": "viewport", tabindex: "0", role: "group", "aria-label": "Page", onwheel: onWheel, onscroll: () => { S.rect = null; }, ondragover: onDragOver, ondrop: onDrop }, stage);
  }

  //: One row: what it will be called, what the pad has to say, where the pointer is, the page, the zoom, and the two ways
  //: out. They were three rows, and took a tenth of the window from the page.
  function buildFoot() {
    const saving = typeof S.host.save === "function";
    return h("div", { class: "sp-foot", "data-sp": "foot" },
      saving && S.host.captionHint ? h("textarea", { rows: "1", class: "sp-caption", "data-sp": "caption", placeholder: S.host.captionHint, "aria-label": "Note for this sketch", oninput: growCaption, onkeydown: (e) => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) { e.preventDefault(); saveNote(); } } }) : null,
      h("span", { class: "status sp-message", role: "status", "data-sp": "message" }),
      h("span", { class: "sp-readout", "data-sp": "readout", "aria-hidden": "true" }),
      page.buildButton(),
      h("span", { class: "sp-zoom", role: "group", "aria-label": "Zoom", "data-sp": "zoom-group", "data-rove": "" },
        iconButton("magnifying-glass-minus", "Zoom out", () => stepZoom(-1), { key: "-" }),
        h("span", { class: "sp-zoom-value", "data-sp": "zoom" }),
        iconButton("magnifying-glass-plus", "Zoom in", () => stepZoom(1), { key: "+" })),
      wordButton("download-simple", "Download", downloadPng, { class: `${saving ? "ghost" : ""} sp-word-btn sp-download`.trim(), "data-sp": "download", title: "Download PNG", "aria-label": "Download PNG" }),
      saving ? h("button", { type: "button", class: "sp-word-btn sp-save", "data-sp": "save", "aria-disabled": "true", title: "Draw something first", onclick: saveNote }, S.host.saveLabel) : null);
  }

  //: A whole note fits under the sketch: the field takes the lines it is given, up to the height in sketch-pad.css, then
  //: scrolls. A page that fills the window is fitted again to the room left.
  function growCaption() {
    keepSoon();
    const { caption } = S.el;
    if (!caption) return;
    const was = caption.offsetHeight;
    caption.style.height = "";
    caption.classList.toggle("sp-long", caption.value.includes("\n") || caption.scrollHeight > caption.clientHeight + 2);
    if (caption.classList.contains("sp-long")) caption.style.height = `${caption.scrollHeight + 2}px`;
    if (caption.offsetHeight !== was && S.fitted) fit();
  }

  let colour = null;
  let page = null;
  let select = null;

  function build(root) {
    root.replaceChildren();
    root.classList.add("sp-root");
    colour = parts.colour(P);
    page = parts.page(P);
    select = parts.select(P);
    const bar = h("div", { class: "dock sp-bar", "data-dock-name": "sketch", role: "toolbar", "aria-label": "Colours, size and the sketch", "data-sp": "bar" },
      colour.buildWells(),
      h("div", { class: "sp-style", id: "sp-style", "data-sp": "style" }, colour.buildPalette(), colour.buildStroke()),
      buildActions());
    const file = h("input", { type: "file", accept: "image/png, image/jpeg, image/gif, image/webp", class: "sp-hidden", "data-sp": "picture-file", "aria-label": "Choose a picture to put on the page", onchange: onPicture });
    root.append(buildHead(), bar, h("div", { class: "sp-body", "data-sp": "body" }, buildTools(), buildStage()), buildFoot(), page.buildPanel(), file);
    S.el = {};
    S.zoomField = null;
    for (const node of root.querySelectorAll("[data-sp]")) S.el[camel(node.dataset.sp)] = node;
    S.el.inkCtx = S.el.inkCanvas.getContext("2d", { willReadFrequently: true });
    S.el.previewCtx = S.el.preview.getContext("2d");
    S.el.paperCtx = S.el.paperCanvas.getContext("2d");
    S.colRows = [...root.querySelectorAll("[data-sp-cols]")];
    S.tight = 0;
    S.host.scrollRow?.(S.el.colourRow);
    S.shown = { doc: null, ops: null };
    for (const [opener, panel] of [[S.el.page, S.el.pagePanel], [S.el.styleToggle, S.el.style]]) opener.setAttribute("aria-controls", panel.id);
    wireHelp();
    root.addEventListener("focusin", onRoveFocus);
    S.unresize?.();
    S.unresize = S.host.onResize?.({
      write: () => {
        S.rect = null;
        if (!viewportWatch && S.open && S.fitted) fit();
      },
    });
    arrange();
  }

  function camel(name) {
    return name.replace(/-([a-z])/g, (_, c) => c.toUpperCase());
  }

  //: Where things sit. Wide: the strip over the page, the tools down its side. A phone: the page first and the tools, the
  //: strip and the ways out under it, where a thumb is, with the zoom and the page's button up in the head. The nodes move,
  //: not just their picture, so Tab goes the way the eye does.
  function arrange() {
    const { head, bar, body, rail, foot, viewport, zoomGroup, headActions, style, wells, swap } = S.el;
    pop.closeAll();
    const [phone, fold] = [Boolean(PHONE?.matches), Boolean(FOLD?.matches) || S.tight > 0];
    S.root.classList.toggle("sp-phone", phone);
    S.root.classList.toggle("sp-fold", fold);
    if (phone) {
      head.after(body);
      body.after(rail, bar, foot);
      headActions.prepend(S.el.page, zoomGroup);
      headActions.before(S.el.message);
    } else {
      head.after(bar, body, foot);
      viewport.before(rail);
      S.el.download.before(S.el.message, S.el.readout, S.el.page, zoomGroup);
    }
    //: The panel's colours are said with the wells: the swap goes with whichever row has room for it.
    (fold ? style : wells).append(swap);
    style.classList.toggle("sp-pop", fold);
    for (const [name, value] of [["role", "dialog"], ["aria-label", "Colours, size and style"]]) (fold ? style.setAttribute(name, value) : style.removeAttribute(name));
    if (S.el.caption) S.el.caption.placeholder = phone ? "Note" : S.host.captionHint;
    rail.setAttribute("aria-orientation", phone ? "horizontal" : "vertical");
    showToolCols();
    refreshRove();
  }

  // --- Panels -----------------------------------------------------------------------------

  //: The pad's own panels (the picker, the page, and on a narrow window the colours): one way to open, place and close.
  //: One at a time, but a panel's own button may open another over it. Escape closes the top one and gives its button the
  //: focus back; a press anywhere else closes them and draws nothing.
  const pop = {
    stack: [],
    toggle(opener, panel, first = null) {
      const was = pop.stack.some((p) => p.panel === panel);
      while (pop.stack.length && !pop.stack.at(-1).panel.contains(opener)) pop.close();
      if (was) return;
      pop.stack.push({ opener, panel });
      panel.classList.add("open");
      opener.setAttribute("aria-expanded", "true");
      pop.place();
      refreshRove();
      (first || panel.querySelector("button.active, button[tabindex='0'], button"))?.focus({ preventScroll: true });
    },
    //: Under its button, or over it where there is no room under; always inside the pad.
    place() {
      const r = S.root.getBoundingClientRect();
      for (const { opener, panel } of pop.stack) {
        const o = opener.getBoundingClientRect();
        const [w, height, gap] = [panel.offsetWidth, panel.offsetHeight, 6];
        const [below, above] = [o.bottom - r.top + gap, o.top - r.top - gap - height];
        panel.style.left = `${Math.max(gap, Math.min(o.left - r.left, r.width - w - gap))}px`;
        panel.style.top = `${below + height <= r.height - gap ? below : Math.max(gap, above)}px`;
      }
    },
    close(focus = false) {
      const top = pop.stack.pop();
      if (!top) return false;
      const inside = top.panel.contains(document.activeElement);
      top.panel.classList.remove("open");
      top.opener.setAttribute("aria-expanded", "false");
      if (focus || inside) (top.opener.getClientRects().length ? top.opener : S.el.viewport).focus({ preventScroll: true });
      return true;
    },
    closeAll() {
      while (pop.close());
    },
    outside(e) {
      if (!pop.stack.length || e.target.closest?.("[role='menu'], .action-menu")) return;
      const on = pop.stack.some((p) => p.opener.contains(e.target) || p.panel.contains(e.target));
      while (pop.stack.length && !pop.stack.at(-1).panel.contains(e.target) && !pop.stack.at(-1).opener.contains(e.target)) pop.close();
      if (!on && S.el.stage.contains(e.target)) S.swallow = true;
    },
  };

  // --- One Tab stop per group ---------------------------------------------------------

  //: The rail and each bar group are one Tab stop (roving tabindex, the APG
  //: toolbar pattern): the arrows walk the group, Home and End go to its
  //: ends. Tab crossed 45 stops before; the slider keeps its own arrows.
  function roveItems(group) {
    return [...group.querySelectorAll("button:not(.sp-unpick), input[type=color]")].filter((el) => el.closest("[data-rove]") === group
      && !el.closest("[role=menu], .action-menu") && el.getClientRects().length);
  }

  function setStop(group, item) {
    for (const el of group.querySelectorAll("button, input[type=color]")) {
      if (el.closest("[data-rove]") === group && !el.closest("[role=menu], .action-menu")) el.tabIndex = -1;
    }
    if (item) item.tabIndex = 0;
  }

  //: Keeps each group's stop on a control that is shown: the one already
  //: holding it, else the one that is on, else the first.
  function refreshRove() {
    for (const group of S.root.querySelectorAll("[data-rove]")) {
      const items = roveItems(group);
      const keep = items.find((el) => el.tabIndex === 0)
        || items.find((el) => el.classList.contains("active") || el.getAttribute("aria-pressed") === "true") || items[0];
      setStop(group, keep);
    }
  }

  function onRoveFocus(e) {
    const group = e.target.closest?.("[data-rove]");
    if (group && roveItems(group).includes(e.target)) setStop(group, e.target);
  }

  const ROVE_STEP = { ArrowLeft: -1, ArrowUp: -1, ArrowRight: 1, ArrowDown: 1 };

  function roveKey(e) {
    const group = e.target.closest?.("[data-rove]");
    if (!group || e.ctrlKey || e.metaKey || e.altKey || e.target.closest("[role=menu], .action-menu")) return false;
    if (!(e.key in ROVE_STEP) && e.key !== "Home" && e.key !== "End") return false;
    const items = roveItems(group);
    const at = items.indexOf(e.target);
    if (at < 0) return false;
    const to = e.key === "Home" ? 0 : e.key === "End" ? items.length - 1 : (at + ROVE_STEP[e.key] + items.length) % items.length;
    items[to].focus();
    return true;
  }

  function wireHelp() {
    const button = S.el.helpToggle;
    const panel = S.root.querySelector("#sketch-help");
    if (S.host.wireHelp) {
      S.host.wireHelp(button, panel);
      return;
    }
    button.addEventListener("click", () => {
      const open = panel.classList.toggle("hidden") === false;
      button.setAttribute("aria-expanded", String(open));
    });
  }

  // --- Settings -------------------------------------------------------------------

  function setTool(id) {
    if (!TOOL_BY_ID.has(id)) return;
    commitText();
    cancelPolygon();
    //: A picture is one press, not a way of drawing: the tool in hand stays.
    if (id === "picture") {
      S.el.pictureFile.click();
      return;
    }
    if (id !== "select") select.land();
    if (id !== "picker") {
      S.lastTool = id;
      S.keepPicked = false;
    }
    S.tool = id;
    for (const b of S.root.querySelectorAll(".sp-tool")) {
      const on = b.dataset.tool === id;
      b.classList.toggle("active", on);
      b.setAttribute("aria-pressed", String(on));
    }
    S.el.stage.dataset.tool = id;
    S.el.ring.classList.add("hidden");
    if (!S.el.rail.contains(document.activeElement)) setStop(S.el.rail, S.root.querySelector(`.sp-tool[data-tool="${id}"]`));
    labelSize();
  }

  //: With the Text tool the one slider is the text size, and says so.
  function labelSize() {
    const name = S.tool === "text" ? "Text size" : "Size";
    S.el.sizeLabel.textContent = name;
    S.el.sizeField.title = `${name} ([ and ])`;
  }

  function setSize(n) {
    S.size = Math.max(1, Math.min(48, Math.round(n)));
    S.el.size.value = String(S.size);
    S.el.sizeValue.textContent = String(S.size);
    window.valueField?.refresh(S.root);
    if (S.text) {
      S.text.s = textPx();
      placeText();
    }
  }

  function setMode(mode) {
    S.mode = mode;
    for (const b of S.root.querySelectorAll(".sp-mode")) {
      const on = b.dataset.mode === mode;
      b.classList.toggle("active", on);
      b.setAttribute("aria-pressed", String(on));
    }
  }

  // --- Pictures ---------------------------------------------------------------------------

  function canvas(width, height) {
    const c = document.createElement("canvas");
    c.width = Math.round(width);
    c.height = Math.round(height);
    return c;
  }

  //: A picture from a file or a stored page, as a canvas no larger than a page can show.
  async function load(source) {
    const blob = typeof source === "string" ? spBlob(source) : source;
    const img = await createImageBitmap(blob);
    const k = Math.min(1, 2400 / Math.max(img.width, img.height));
    const c = canvas(Math.max(1, img.width * k), Math.max(1, img.height * k));
    c.getContext("2d").drawImage(img, 0, 0, c.width, c.height);
    img.close?.();
    return c;
  }

  function spBlob(url) {
    const raw = window.atob(url.slice(url.indexOf(",") + 1));
    return new Blob([Uint8Array.from(raw, (c) => c.charCodeAt(0))], { type: "image/png" });
  }

  async function withPicture(file, use) {
    if (!file) return;
    try {
      use(await load(file));
    } catch {
      say("Couldn't load that picture.", true);
    }
  }

  //: Under the ink: what the ink is drawn over and the eraser never touches.
  const setImage = (file) => withPicture(file, (under) => change({ under }));
  const addPicture = (file) => withPicture(file, (src) => select.picture(src));

  function onPicture(e) {
    const file = e.target.files[0];
    e.target.value = "";
    addPicture(file);
  }

  function onDragOver(e) {
    if (![...(e.dataTransfer?.items || [])].some((i) => i.kind === "file")) return;
    e.preventDefault();
    e.stopPropagation();
    e.dataTransfer.dropEffect = "copy";
  }

  function onDrop(e) {
    const file = [...(e.dataTransfer?.files || [])].find((f) => f.type.startsWith("image/"));
    e.preventDefault();
    e.stopPropagation();
    if (file) addPicture(file);
    else say("Only a picture can go on the page.");
  }

  // --- The page and its canvases --------------------------------------------------------------

  function env() {
    return { getStroke: S.host.getStroke, highlighter: S.host.highlighter, font: S.font, page: S.doc, canvas };
  }

  //: Paints what the page and the canvases differ by: a new mark is one more stroke of paint, anything else the page again.
  function render() {
    const { doc, shown } = S;
    const was = shown.doc;
    if (!was || was.w !== doc.w || was.h !== doc.h) {
      for (const c of [S.el.paperCanvas, S.el.inkCanvas, S.el.preview]) {
        c.width = doc.w * RES;
        c.height = doc.h * RES;
        c.getContext("2d").setTransform(RES, 0, 0, RES, 0, 0);
      }
      shown.ops = null;
      shown.doc = null;
      fit();
    }
    if (!shown.doc || ["paper", "pattern", "under"].some((key) => was[key] !== doc[key])) page.paint(S.el.paperCtx, doc);
    shown.doc = doc;
    paintInk(doc.ops);
    page.show();
  }

  function paintInk(ops) {
    const old = S.shown.ops;
    const more = old && old.length <= ops.length && old.every((op, i) => op === ops[i]);
    if (!more) S.el.inkCtx.clearRect(0, 0, S.doc.w, S.doc.h);
    for (const op of more ? ops.slice(old.length) : ops) ink.paint(S.el.inkCtx, op, env());
    S.shown.ops = ops;
  }

  function clearPreview() {
    S.el.previewCtx.clearRect(0, 0, S.doc.w, S.doc.h);
  }

  //: The mark being drawn, on the layer over the ink: whole each time, so a highlighter is one band at one strength and
  //: Escape has nothing to take back.
  function hand(op) {
    clearPreview();
    ink.paint(S.el.previewCtx, op, env());
  }

  // --- Zoom -------------------------------------------------------------------------

  //: The level is the app's one number field (value-field.js): typed, or picked from its list (the owner, 2026-12-22:
  //: "cant type a number or select from more zoom numbers").
  function zoomField() {
    return (S.zoomField ||= valueField(S.el.zoom, {
      value: 100,
      min: ZOOMS[0] * 100,
      max: ZOOMS.at(-1) * 100,
      label: "Zoom percent",
      format: (v) => `${Math.round(v)}%`,
      presets: [...ZOOMS.map((z) => Math.round(z * 100)), { label: "Fit the page", run: fit }],
      onCommit: (v) => {
        S.fitted = false;
        applyZoom(v / 100);
      },
    }));
  }

  //: `anchor` is a point of the window ({ x, y }): what is under it stays under it.
  function applyZoom(z, anchor = null) {
    const vp = S.el.viewport;
    const was = S.zoom;
    const from = anchor ? S.el.stage.getBoundingClientRect() : null;
    S.zoom = Math.max(ZOOMS[0], Math.min(ZOOMS[ZOOMS.length - 1], z));
    S.el.stage.style.width = `${Math.round(S.doc.w * S.zoom)}px`;
    S.el.stage.style.height = `${Math.round(S.doc.h * S.zoom)}px`;
    zoomField().set(Math.round(S.zoom * 100));
    S.rect = null;
    if (from) {
      const to = S.el.stage.getBoundingClientRect();
      vp.scrollLeft += to.left + ((anchor.x - from.left) / was) * S.zoom - anchor.x;
      vp.scrollTop += to.top + ((anchor.y - from.top) / was) * S.zoom - anchor.y;
    }
    placeText();
    if (S.sel) select.draw();
  }

  //: As large as the room allows, twice its size at most.
  function fitZoom() {
    const vp = S.el.viewport;
    const pad = parseFloat(getComputedStyle(vp).paddingLeft) * 2 || 0;
    const room = Math.min((vp.clientWidth - pad) / S.doc.w, (vp.clientHeight - pad) / S.doc.h);
    return Math.max(ZOOMS[0], Math.min(2, room > 0 ? room : 1));
  }

  function fit() {
    S.fitted = true;
    applyZoom(fitZoom());
  }

  function stepZoom(dir, anchor = null) {
    S.fitted = false;
    const next = dir > 0 ? ZOOMS.find((z) => z > S.zoom + 0.001) : [...ZOOMS].reverse().find((z) => z < S.zoom - 0.001);
    applyZoom(next ?? S.zoom, anchor);
  }

  function onWheel(e) {
    if (!(e.ctrlKey || e.metaKey)) return;
    e.preventDefault();
    stepZoom(e.deltaY < 0 ? 1 : -1, { x: e.clientX, y: e.clientY });
  }

  //: Two fingers zoom and slide the page; whatever the first had started is let go.
  function pinch(e) {
    const [a, b] = [...S.touches.values()];
    const now = { d: Math.hypot(a.x - b.x, a.y - b.y), x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 };
    if (!S.pinch) {
      cancelDrag();
      S.pinch = now;
      return;
    }
    e.preventDefault();
    const vp = S.el.viewport;
    S.fitted = false;
    applyZoom(S.zoom * (now.d / (S.pinch.d || 1)), S.pinch);
    vp.scrollLeft -= now.x - S.pinch.x;
    vp.scrollTop -= now.y - S.pinch.y;
    S.pinch = now;
  }

  function touch(e, down) {
    if (e.pointerType !== "touch") return false;
    if (down || S.touches.has(e.pointerId)) S.touches.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (S.touches.size === 2) pinch(e);
    return S.touches.size > 1 || Boolean(S.pinch);
  }

  function untouch(e) {
    S.touches.delete(e.pointerId);
    if (!S.touches.size) S.pinch = null;
  }

  // --- Pointer --------------------------------------------------------------------------

  //: The press in page pixels. The stage's box is read once per gesture and
  //: again only after a zoom or a scroll, so a stroke reads no layout per move.
  function point(e) {
    if (!S.rect) S.rect = S.el.inkCanvas.getBoundingClientRect();
    const r = S.rect;
    return { x: ((e.clientX - r.left) / r.width) * S.doc.w, y: ((e.clientY - r.top) / r.height) * S.doc.h };
  }

  function mods(e) {
    return { shift: e.shiftKey, alt: e.altKey };
  }

  function onDown(e) {
    if (S.swallow) {
      S.swallow = false;
      return;
    }
    if (e.button !== undefined && e.button !== 0) return;
    if (e.target.closest?.(".sp-text-editor")) return;
    e.preventDefault();
    if (touch(e, true)) return;
    //: The keys follow the hand: a press on the page takes the focus off the caption or a button.
    if (S.tool !== "text") S.el.viewport.focus({ preventScroll: true });
    S.rect = null;
    const p = point(e);
    if (e.altKey && TOOL_BY_ID.get(S.tool).brush) {
      pickColour(p);
      return;
    }
    DOWN[S.tool]?.(p, e);
    if (S.drag) S.el.stage.setPointerCapture?.(e.pointerId);
  }

  function onMove(e) {
    if (touch(e, false)) return;
    const p = point(e);
    showPos(p);
    moveRing(e, p);
    if (S.poly) {
      drawPolygonPreview(p, e);
      return;
    }
    if (S.drag) MOVE[S.drag.kind]?.(p, e);
  }

  function onUp(e) {
    untouch(e);
    const drag = S.drag;
    S.drag = null;
    if (!drag) return;
    UP[drag.kind]?.(point(e), e, drag);
    showBox("");
    if (S.refit && S.fitted) fit();
    S.refit = false;
  }

  function onCancelPointer(e) {
    untouch(e);
    cancelDrag();
  }

  function onLeave() {
    S.el.ring.classList.add("hidden");
    showPos(null);
  }

  function onDouble(e) {
    if (S.tool === "polygon" && S.poly) {
      e.preventDefault();
      closePolygon();
    }
  }

  //: **A mouse carries its brush as the cursor itself** (the owner, 2026-12-23: the dot "is a little behind when I
  //: move"): the system draws a cursor where the hand is, and a page can only draw one where it was. Up to CURSOR_MAX,
  //: the largest picture browsers take; a wider brush and a pen, whose width follows its pressure, keep the ring.
  const CURSOR_MAX = 120;
  function brushCursor(d) {
    const { stage } = S.el;
    const key = d && d + 4 <= CURSOR_MAX ? [Math.round(d * 2) / 2, ...ringLook()].join("|") : "";
    if (S.cursorKey === key) return Boolean(key);
    S.cursorKey = key;
    stage.style.cursor = key ? `${dotCursor(Math.round(d * 2) / 2)}, crosshair` : "";
    return Boolean(key);
  }

  //: A dot of a few pixels is lost on a page, so a small one has the crosshair's arms round it.
  function dotCursor(d) {
    const [erase, halo] = [S.tool === "eraser", ringHalo()];
    const arms = d < 10 ? 7 : 0;
    const box = Math.ceil(d + 4 + arms * 2);
    const at = box / 2;
    const r = d / 2;
    const arm = [[0, -1], [0, 1], [-1, 0], [1, 0]].map(([x, y]) => `M${at + x * (r + 3)} ${at + y * (r + 3)}l${x * (arms - 2)} ${y * (arms - 2)}`).join("");
    const fill = erase ? "none" : S.ink;
    const see = S.tool === "highlighter" ? 0.45 : 1;
    const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${box}" height="${box}"><circle cx="${at}" cy="${at}" r="${r + 0.5}" fill="${fill}" fill-opacity="${see}" stroke="${halo}"/>${arms ? `<path d="${arm}" stroke="${halo}"/>` : ""}</svg>`;
    return `url("data:image/svg+xml,${encodeURIComponent(svg)}") ${Math.floor(at)} ${Math.floor(at)}`;
  }

  //: The ring that shows a brush's width under the pointer: a positioned div,
  //: moved by a transform, so hovering paints nothing on the canvases.
  function moveRing(e, p) {
    const tool = TOOL_BY_ID.get(S.tool);
    const ring = S.el.ring;
    const d = Math.max(4, brushWidth(e) * S.zoom);
    const own = brushCursor(tool.brush && e.pointerType === "mouse" ? d : 0);
    if (own || !tool.brush || e.pointerType === "touch") {
      ring.classList.add("hidden");
      return;
    }
    ring.classList.remove("hidden");
    ring.style.width = `${d}px`;
    ring.style.height = `${d}px`;
    tintRing(ring);
    ring.style.transform = `translate(${p.x * S.zoom - d / 2}px, ${p.y * S.zoom - d / 2}px)`;
  }

  //: What the ring and the cursor are drawn from: redone only when colour, paper, tool or theme moves.
  function ringLook() {
    const root = document.documentElement;
    return [S.tool, S.tool === "eraser" ? "" : S.ink, S.doc.paper, root.getAttribute("data-theme"), root.className];
  }

  //: A halo in whichever of the theme's two tokens (`--ink`, `--modal-bg-opaque`) stands further from the paper keeps
  //: the brush seen when the ink is close to the paper.
  function ringHalo() {
    const { ring } = S.el;
    //: A see-through page is judged as the light squares it is shown on.
    const paper = S.doc.paper === "none" ? 0.8 : parts.tint.luma(S.doc.paper);
    //: A token can be a relative colour (a "from" colour), so it is read back
    //: resolved, as the ring's own `color`, never parsed from its declared text.
    //: A hidden ring still answers for its colour.
    const seen = ["--ink", "--modal-bg-opaque"].map((token) => {
      ring.style.color = `var(${token})`;
      const { color } = getComputedStyle(ring);
      ring.style.color = "";
      return [Math.abs(parts.tint.luma(color) - paper), color];
    });
    return seen[0][0] >= seen[1][0] ? seen[0][1] : seen[1][1];
  }

  //: The ring takes the ink's colour (the eraser keeps the theme's own ink: it lays down none).
  function tintRing(ring) {
    const key = ringLook().join("|");
    if (ring.dataset.tint === key) return;
    ring.dataset.tint = key;
    const erase = S.tool === "eraser";
    //: Inline, over sketch-pad.css's `.sp-ring` border and halo, which stay the eraser's (an open ring) and the default; a brush shows filled as it will paint (L-general-442).
    ring.style.borderColor = erase ? "" : S.ink;
    ring.style.background = erase ? "" : S.tool === "highlighter" ? `color-mix(in srgb, ${S.ink} 45%, transparent)` : S.ink;
    ring.style.boxShadow = `0 0 0 1px ${ringHalo()}`;
  }

  function brushWidth(e) {
    if (S.tool === "highlighter") return highlighterWidth();
    if (S.tool === "eraser") return S.size * 3;
    //: A pen's pressure, when the device reports one (0.5 is "no
    //: pressure" for a mouse, so it changes nothing there).
    return Math.max(1, S.size * (S.tool === "brush" ? 0.4 + penPressure(e) * 1.2 : 1));
  }

  function highlighterWidth() {
    const hl = S.host.highlighter;
    return Math.min(hl.maxWidth, Math.max(hl.minWidth, S.size * hl.widthMultiplier));
  }

  const penPressure = (e) => (e && e.pointerType === "pen" && e.pressure > 0 ? e.pressure : 0.5);

  // --- Brushes ----------------------------------------------------------------------------

  function startStroke(p, e) {
    const w = S.tool === "highlighter" ? highlighterWidth() : S.size;
    const free = [[p.x, p.y, penPressure(e)]];
    S.drag = { kind: "stroke", free, op: { t: S.tool, c: S.ink, w, pts: free, pen: Boolean(e && e.pointerType === "pen") }, still: p };
    hand(S.drag.op);
  }

  function moveStroke(p, e) {
    const d = S.drag;
    if (d.neat) return;
    const events = e.getCoalescedEvents ? e.getCoalescedEvents() : [];
    for (const ce of events.length > 1 ? events : [e]) {
      const q = point(ce);
      d.free.push([q.x, q.y, penPressure(ce)]);
    }
    //: Shift makes the stroke a straight line from where it started, as the board's pens do.
    if (e.shiftKey) {
      const [x0, y0] = d.free[0];
      const end = ink.spSnap45(x0, y0, p.x, p.y);
      d.op = { ...d.op, pts: [[x0, y0, 0.5], [end.x, end.y, 0.5]] };
    } else if (d.op.pts !== d.free) d.op = { ...d.op, pts: d.free };
    hand(d.op);
    if (Math.hypot(p.x - d.still.x, p.y - d.still.y) * S.zoom < 4) return;
    d.still = p;
    clearTimeout(d.timer);
    if (d.op.t !== "highlighter" && !e.shiftKey) d.timer = setTimeout(tidyHeld, HOLD_MS, d);
  }

  //: Held still at the end: the stroke becomes the line, arrow, box, ring or corners it was near enough to.
  function tidyHeld(d) {
    if (S.drag !== d || d.free.length < 8) return;
    d.neat = ink.tidy(d.op, window.InkShapes?.recognise);
    if (d.neat) hand(d.neat);
  }

  //: A tidied stroke is two steps, so one Undo gives back the line as it was drawn.
  function endStroke(_p, _e, d) {
    clearTimeout(d.timer);
    clearPreview();
    add({ ...d.op, pts: [...d.op.pts], done: true });
    if (!d.neat) return;
    change({ ops: [...S.doc.ops.slice(0, -1), d.neat] });
    say("Tidied. Undo gives your own line back.");
  }

  //: The eraser works on the ink as it goes, since there is nothing to show a hole on; the marks learn of it at the end.
  function startErase(p) {
    S.drag = { kind: "erase", pts: [[p.x, p.y]], w: S.size * 3 };
    rubLive(S.drag.pts);
  }

  function rubLive(pts) {
    ink.erase(S.el.inkCtx, pts, S.drag.w);
    S.shown.ops = null;
  }

  function moveErase(p, e) {
    const d = S.drag;
    const from = d.pts.length - 1;
    const events = e.getCoalescedEvents ? e.getCoalescedEvents() : [];
    for (const ce of events.length > 1 ? events : [e]) {
      const q = point(ce);
      d.pts.push([q.x, q.y]);
    }
    rubLive(d.pts.slice(from));
  }

  function endErase(_p, _e, d) {
    change({ ops: ink.rub(S.doc.ops, d.pts, d.w, env()) });
    paintInk(S.doc.ops);
  }

  // --- Shapes ------------------------------------------------------------------------------

  function shapeOp(kind, d, p, m) {
    const base = { t: kind, c: S.ink, w: S.size };
    if (kind === "line" || kind === "arrow") return { ...base, ...ink.spLineEnds(d.x0, d.y0, p.x, p.y, m) };
    const b = ink.spBox(d.x0, d.y0, p.x, p.y, m);
    return { ...base, f: S.fill, m: S.mode, x: b.x, y: b.y, bw: b.w, bh: b.h };
  }

  function startShape(p) {
    S.drag = { kind: "shape", x0: p.x, y0: p.y };
  }

  function moveShape(p, e) {
    const op = shapeOp(S.tool, S.drag, p, mods(e));
    hand(op);
    showBox(sizeOf(op));
  }

  function sizeOf(op) {
    if ("bw" in op) return `${Math.round(op.bw)} × ${Math.round(op.bh)}`;
    const deg = Math.round((Math.atan2(op.y2 - op.y1, op.x2 - op.x1) * 180) / Math.PI);
    return `${Math.round(Math.hypot(op.x2 - op.x1, op.y2 - op.y1))} px, ${(360 - deg) % 360}°`;
  }

  function endShape(p, e, d) {
    clearPreview();
    if (Math.hypot(p.x - d.x0, p.y - d.y0) >= 2) add(shapeOp(S.tool, d, p, mods(e)));
  }

  // --- Polygon ----------------------------------------------------------------------------------

  function polygonDown(p, e) {
    if (!S.poly) {
      S.poly = { points: [p] };
      return;
    }
    const first = S.poly.points[0];
    const near = Math.hypot(p.x - first.x, p.y - first.y) * S.zoom < 10;
    if (near && S.poly.points.length > 2) {
      closePolygon();
      return;
    }
    S.poly.points.push(polygonPoint(p, e));
  }

  function polygonPoint(p, e) {
    const last = S.poly.points[S.poly.points.length - 1];
    return e.shiftKey ? ink.spSnap45(last.x, last.y, p.x, p.y) : p;
  }

  const polygonOp = (points) => ({ t: "poly", c: S.ink, f: S.fill, m: S.mode, w: S.size, pts: points.map((pt) => [pt.x, pt.y]) });

  function drawPolygonPreview(p, e) {
    hand({ ...polygonOp([...S.poly.points, polygonPoint(p, e)]), open: true });
  }

  function closePolygon() {
    const poly = S.poly;
    S.poly = null;
    clearPreview();
    if (poly && poly.points.length > 2) add(polygonOp(poly.points));
  }

  function cancelPolygon() {
    if (!S.poly) return false;
    S.poly = null;
    clearPreview();
    return true;
  }

  // --- Fill and dropper ----------------------------------------------------------------------------

  //: What the page shows as one picture; without its pattern for Fill, which would stop at every line of a grid.
  function composite(pattern = true) {
    const c = canvas(S.doc.w * RES, S.doc.h * RES);
    const ctx = c.getContext("2d", { willReadFrequently: true });
    ctx.setTransform(RES, 0, 0, RES, 0, 0);
    page.paint(ctx, S.doc, pattern);
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.drawImage(S.el.inkCanvas, 0, 0);
    return c;
  }

  function fillAt(p) {
    const seen = composite(false);
    const { width, height } = seen;
    const [x, y] = [Math.floor(p.x * RES), Math.floor(p.y * RES)];
    if (x < 0 || y < 0 || x >= width || y >= height) return;
    const mask = ink.spFloodMask(seen.getContext("2d").getImageData(0, 0, width, height).data, width, height, x, y);
    const image = seen.getContext("2d").createImageData(width, height);
    const [r, g, b] = parts.tint.rgb(S.ink);
    for (let i = 0; i < mask.length; i += 1) if (mask[i]) image.data.set([r, g, b, 255], i * 4);
    const area = ink.painted(image.data, width, height);
    const src = canvas(area.w, area.h);
    src.getContext("2d").putImageData(image, -area.x, -area.y);
    add({ t: "pic", x: area.x / RES, y: area.y / RES, w: area.w / RES, h: area.h / RES, src });
  }

  function pickColour(p) {
    const at = (n, most) => Math.max(0, Math.min(most * RES - 1, Math.floor(n * RES)));
    const [r, g, b, a] = composite().getContext("2d").getImageData(at(p.x, S.doc.w), at(p.y, S.doc.h), 1, 1).data;
    if (!a) {
      say("There is no colour there.");
      return;
    }
    colour.picked(parts.tint.hex(r, g, b));
    if (S.tool === "picker") setTool(S.lastTool);
  }

  // --- Text --------------------------------------------------------------------------------------------

  function textPx() {
    return Math.max(12, S.size * 4);
  }

  //: Typed in place, on the page, in the ink colour and the size it will be drawn at: what you see while typing is what
  //: lands. A press on text already there opens it again, in its own colour and size.
  function startText(p) {
    if (S.text) {
      commitText();
      return;
    }
    const { ops } = S.doc;
    const at = select.under(p);
    const old = ops[at]?.t === "text" ? ops[at] : null;
    const input = h("textarea", { class: "sp-text-editor", rows: "1", wrap: "off", "aria-label": "Text to place", spellcheck: "true" });
    S.text = { x: old ? old.x : p.x, y: old ? old.y : p.y, c: old ? old.c : S.ink, s: old ? old.s : textPx(), input, at: old ? at : -1 };
    if (old) {
      input.value = old.text;
      paintInk(select.without(at));
    }
    S.el.stage.append(input);
    placeText();
    input.addEventListener("keydown", onTextKey);
    input.addEventListener("input", growText);
    input.addEventListener("blur", () => setTimeout(() => S.text?.input === input && !S.root.contains(document.activeElement?.closest?.(".sp-bar, .sp-pop")) && commitText(), 0));
    requestAnimationFrame(() => input.focus());
  }

  function placeText() {
    if (!S.text) return;
    const { input, x, y, s, c } = S.text;
    input.style.left = `${x * S.zoom}px`;
    input.style.top = `${y * S.zoom}px`;
    input.style.fontSize = `${s * S.zoom}px`;
    input.style.color = c;
    //: Inside the page: past its edge the canvas clips the text anyway, and
    //: an unclamped box overhung the page by 830px at size 24.
    input.style.maxWidth = `${Math.max(0, (S.doc.w - x) * S.zoom)}px`;
    input.style.maxHeight = `${Math.max(0, (S.doc.h - y) * S.zoom)}px`;
    growText();
  }

  function growText() {
    const input = S.text?.input;
    if (!input) return;
    const lines = input.value.split("\n");
    input.rows = lines.length;
    input.cols = Math.max(4, ...lines.map((l) => l.length + 1));
  }

  function onTextKey(e) {
    e.stopPropagation();
    if (e.key === "Escape" || (e.key === "Enter" && !e.shiftKey)) {
      e.preventDefault();
      commitText();
    }
  }

  function commitText() {
    const t = S.text;
    if (!t) return;
    S.text = null;
    const text = t.input.value.replace(/\s+$/, "");
    t.input.remove();
    const { ops } = S.doc;
    const old = ops[t.at];
    if (text === (old?.text || "") && (!old || (old.c === t.c && old.s === t.s))) {
      paintInk(ops);
      return;
    }
    const lines = text.split("\n");
    const ctx = S.el.previewCtx;
    ctx.save();
    ctx.font = `${t.s}px ${S.font}`;
    const wide = Math.max(...lines.map((line) => ctx.measureText(line).width));
    ctx.restore();
    const op = text ? [{ t: "text", c: t.c, s: t.s, x: t.x, y: t.y, w: wide + 4, h: lines.length * t.s * 1.25 + 4, text }] : [];
    change({ ops: old ? [...ops.slice(0, t.at), ...op, ...ops.slice(t.at + 1)] : [...ops, ...op] });
  }

  //: Escape places what was typed, as a click elsewhere does: it discarded
  //: it silently.
  function placeTextInHand() {
    if (!S.text) return false;
    commitText();
    return true;
  }

  function dropText() {
    S.text?.input.remove();
    S.text = null;
  }

  // --- What each tool does --------------------------------------------------------------------------

  const DOWN = {
    select: (p, e) => select.down(p, e),
    pencil: startStroke,
    brush: startStroke,
    highlighter: startStroke,
    eraser: startErase,
    line: startShape,
    arrow: startShape,
    rect: startShape,
    ellipse: startShape,
    polygon: polygonDown,
    text: startText,
    fill: (p) => fillAt(p),
    picker: (p) => pickColour(p),
  };
  const MOVE = { stroke: moveStroke, erase: moveErase, shape: moveShape, marquee: (p) => select.sweep(p), move: (p) => select.move(p), grip: (p, e) => select.resize(p, e) };
  const UP = { stroke: endStroke, erase: endErase, shape: endShape, marquee: (p, e, d) => select.take(p, e, d) };

  //: Escape in the middle of a stroke or a shape: nothing lands, and the release that follows does nothing. A selection
  //: goes back to where the drag found it.
  function cancelDrag() {
    const d = S.drag;
    if (!d) return false;
    clearTimeout(d.timer);
    S.drag = null;
    clearPreview();
    if (d.was) S.sel.at = d.was;
    if (S.sel) select.draw();
    else paintInk(S.doc.ops);
    showBox("");
    return true;
  }

  // --- History ----------------------------------------------------------------------------------------------

  function change(patch) {
    if (Object.keys(patch).every((key) => patch[key] === S.doc[key])) return;
    S.undo.push(S.doc);
    S.redo = [];
    S.doc = { ...S.doc, ...patch };
    trimUndo();
    settled();
  }

  const add = (op) => change({ ops: [...S.doc.ops, op] });

  function settled() {
    setDirty(true);
    render();
    showHistory();
  }

  //: The oldest steps go first: past the depth, or while the pictures only Undo still holds are more than their share.
  function trimUndo() {
    if (S.undo.length > UNDO_DEPTH) S.undo.shift();
    const bytes = () => {
      const seen = new Set(S.undo.flatMap((doc) => [doc.under, ...doc.ops.map((op) => op.src)]).filter(Boolean));
      return [...seen].reduce((n, c) => n + c.width * c.height * 4, 0);
    };
    while (S.undo.length > 1 && bytes() > UNDO_BYTES) S.undo.shift();
  }

  //: Whatever is in hand is put down first, so a step back is a step of the page and never half a gesture.
  function putDown() {
    cancelDrag();
    commitText();
    cancelPolygon();
    select.land();
  }

  function step(from, to, none) {
    putDown();
    if (!from.length) {
      say(none);
      return;
    }
    to.push(S.doc);
    S.doc = from.pop();
    settled();
    say("");
  }

  const undo = () => step(S.undo, S.redo, "Nothing to undo.");
  const redo = () => step(S.redo, S.undo, "Nothing to redo.");

  function showHistory() {
    S.el.undo.setAttribute("aria-disabled", String(!S.undo.length));
    S.el.redo.setAttribute("aria-disabled", String(!S.redo.length));
  }

  //: The bin takes what is held, when something is: a finger has no Delete key.
  function clearInk() {
    commitText();
    cancelPolygon();
    if (select.remove()) return say("Removed. Undo brings it back.");
    if (!S.doc.ops.length) return say("Nothing to clear.");
    change({ ops: [] });
    return say("Cleared. Undo brings it back.");
  }

  function inHand() {
    const name = S.sel ? "Remove what is selected" : "Clear the ink";
    S.el.clear.title = name;
    S.el.clear.setAttribute("aria-label", name);
  }

  // --- Keys ------------------------------------------------------------------------------------------------------

  function onKey(e) {
    if (!S.open) return;
    //: Only keys meant for the pad: a dialog over it (the close confirm, the
    //: app's help popover) holds the focus outside it, and a "b" there
    //: changed the tool behind the dialog.
    if (e.target !== document.body && !S.root.contains(e.target)) return;
    if (e.target.closest?.(".colour-picker")) return;
    if (e.key === "Escape") {
      onEscape(e);
      return;
    }
    if (typingIn(e.target)) return;
    if (roveKey(e)) {
      e.preventDefault();
      e.stopPropagation();
      return;
    }
    if ((e.ctrlKey || e.metaKey) && chordKey(e)) {
      e.preventDefault();
      e.stopPropagation();
      return;
    }
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    if (plainKey(e)) {
      e.preventDefault();
      e.stopPropagation();
    }
  }

  function typingIn(target) {
    return Boolean(target && (target.isContentEditable || ["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName)) && target.type !== "range" && target.type !== "color");
  }

  //: Escape takes back what is in hand before it closes anything: a shape
  //: being drawn, a polygon, an open panel, a selection. Only an Escape with
  //: nothing in hand reaches the page, which closes the pad.
  function onEscape(e) {
    if (e.target.closest?.("[role='menu'], .colour-picker, .sp-help:not(.hidden)")) return;
    const spent = cancelDrag() || cancelPolygon() || placeTextInHand() || pop.close(true) || select.land() || closeOwnHelp();
    if (!spent) return;
    e.preventDefault();
    e.stopImmediatePropagation();
  }

  //: The pad's own '?' (no host help recipe, so the standalone page): the
  //: app's popover takes its Escape in menus.js.
  function closeOwnHelp() {
    const panel = S.root.querySelector(".sp-help:not(.help-popover):not(.hidden)");
    if (S.host.wireHelp || !panel) return false;
    panel.classList.add("hidden");
    S.root.querySelector("[data-sp=help-toggle]").setAttribute("aria-expanded", "false");
    return true;
  }

  function chordKey(e) {
    const k = e.key.toLowerCase();
    if (k === "z") (e.shiftKey ? redo : undo)();
    else if (k === "y") redo();
    else if (k === "a") select.all();
    else if (k === "0") fit();
    else return false;
    return true;
  }

  //: A character key alone: off with the app's single-key shortcuts
  //: (WCAG 2.1.4), as the tool letters are.
  const SINGLE = {
    "[": () => setSize(S.size - (S.size > 10 ? 2 : 1)),
    "]": () => setSize(S.size + (S.size >= 10 ? 2 : 1)),
    "+": () => stepZoom(1),
    "=": () => stepZoom(1),
    "-": () => stepZoom(-1),
    "0": () => fit(),
  };
  //: These three act only on a polygon or a selection in hand; otherwise
  //: the key is left alone, so Enter still presses a focused button (it
  //: was swallowed, and the help '?' would not open from the keyboard).
  const PLAIN = {
    Enter: () => Boolean(S.poly) && (closePolygon(), true),
    Delete: () => select.remove(),
    Backspace: () => (S.poly ? (popPolygonPoint(), true) : select.remove()),
  };
  const NUDGE = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] };

  function plainKey(e) {
    if (NUDGE[e.key] && S.sel && e.target.type !== "range") {
      const [dx, dy] = NUDGE[e.key];
      const step = e.shiftKey ? 10 : 1;
      select.nudge(dx * step, dy * step);
      return true;
    }
    if (PLAIN[e.key]) return PLAIN[e.key]() !== false;
    if (!S.host.singleKeys()) return false;
    if (SINGLE[e.key]) return SINGLE[e.key]() !== false;
    const k = e.key.toUpperCase();
    if (k === "X") {
      colour.swap();
      return true;
    }
    const tool = TOOLS.find((t) => t.key === k);
    if (!tool) return false;
    setTool(tool.id);
    return true;
  }

  function popPolygonPoint() {
    S.poly.points.pop();
    if (!S.poly.points.length) cancelPolygon();
  }

  // --- Status -----------------------------------------------------------------------------------------------------

  //: The readout is written once a frame at most: a pointer reports far more often than a screen draws. The size of what is
  //: being drawn wins over where the pointer is.
  function showPos(p) {
    S.status.pos = p && p.x >= 0 && p.y >= 0 && p.x <= S.doc.w && p.y <= S.doc.h ? `${Math.round(p.x)}, ${Math.round(p.y)}` : "";
    queueStatus();
  }

  function showBox(text) {
    S.status.size = text || "";
    queueStatus();
  }

  function queueStatus() {
    if (S.statusFrame) return;
    S.statusFrame = requestAnimationFrame(() => {
      S.statusFrame = 0;
      const text = S.status.size || S.status.pos;
      if (S.el.readout.textContent !== text) S.el.readout.textContent = text;
    });
  }

  //: One line at the foot (a phone has it in the head, in the title's place while it says something); an error is in the
  //: error colour, its whole text on the title when the row cuts it short.
  function say(text, error = false) {
    const el = S.el.message;
    if (!el) return;
    el.textContent = text;
    el.title = text;
    el.classList.toggle("sp-error", error);
    S.el.head.classList.toggle("sp-told", Boolean(text));
  }

  //: Save says why it cannot run yet rather than going dead (DESIGN: a
  //: control that does not apply is `aria-disabled` and its press says why).
  function setDirty(on) {
    S.dirty = on;
    if (on) keepSoon();
    else dropKept();
    if (!S.el.save) return;
    S.el.save.setAttribute("aria-disabled", String(!on));
    S.el.save.title = on ? S.host.saveTitle : "Draw something first";
  }

  // --- The page while it is not saved ------------------------------------------------------------------------------

  //: Kept at a pause in the drawing and when the window is left, as the page's own text (sketch-file.js `pack`) with the
  //: caption beside it: whole, since it never leaves this device. A picture is turned into text once.
  const KEEP_AFTER = 700;
  const asUrl = new WeakMap();
  const urlOf = (canvas) => asUrl.get(canvas) || asUrl.set(canvas, canvas.toDataURL("image/png")).get(canvas);

  function keepSoon() {
    if (!S.host?.hold || !S.dirty) return;
    clearTimeout(S.keeping);
    S.keeping = setTimeout(keepNow, KEEP_AFTER);
  }

  function keepNow() {
    clearTimeout(S.keeping);
    S.keeping = 0;
    if (!S.open || !S.dirty) return;
    S.kept = true;
    S.host.hold.keep(JSON.stringify({ page: ink.pack(S.doc, urlOf), caption: S.el.caption?.value || "" }));
  }

  function dropKept() {
    clearTimeout(S.keeping);
    S.keeping = 0;
    if (S.kept) S.host.hold.keep(null);
    S.kept = false;
  }

  //: The page a reload or a crash took away, put back as one step, so Undo gives the clean page. Marks made while it was
  //: being read stay on top of it.
  async function takeKept() {
    const text = await S.host.hold.take();
    const { page: packed, caption = "" } = text ? JSON.parse(text) : {};
    const doc = packed && (await ink.unpack(packed, load));
    if (!doc || !S.open) return;
    S.kept = true;
    change({ ...doc, ops: [...doc.ops, ...S.doc.ops] });
    if (S.el.caption && !S.el.caption.value) S.el.caption.value = caption;
    growCaption();
    fit();
    toast("Your unsaved sketch is back. Undo gives a clean page.", "info");
  }

  // --- Output ------------------------------------------------------------------------------------------------------

  function flatten() {
    commitText();
    select.land();
    closePolygon();
    return composite();
  }

  function pngBlob() {
    return new Promise((resolve) => flatten().toBlob(resolve, "image/png"));
  }

  //: The picture with its page inside it (sketch-file.js), so it opens again as marks; the picture alone when the page is
  //: more than KEEP characters, most of them other pictures. Download is always the picture alone: it is the one to send.
  const KEEP = 6e6;
  async function keptBlob() {
    const blob = await pngBlob();
    const text = ink.pack(ink.shown(S.doc, env()), (c) => c.toDataURL("image/png"));
    if (text.length > KEEP) return blob;
    return new Blob([ink.writePng(new Uint8Array(await blob.arrayBuffer()), text)], { type: "image/png" });
  }

  //: The page as the host's own rows get it: its marks and the picture of it.
  function sketch() {
    putDown();
    return { doc: S.doc, caption: (S.el.caption?.value || "").trim(), png: pngBlob, highlighter: S.host.highlighter, saved: () => { setDirty(false); finishClose(); } };
  }

  async function copyPicture() {
    try {
      //: The promise and not its picture: Safari takes a clipboard write only from inside the press.
      await navigator.clipboard.write([new window.ClipboardItem({ "image/png": pngBlob() })]);
      say("Copied as a picture.");
    } catch {
      say("This browser won't let the sketch be copied. Download it instead.", true);
    }
  }

  async function downloadPng() {
    const blob = await pngBlob();
    //: The app's own way out: named and titled from the caption, and to the exports folder on the desktop.
    if (S.host.download) {
      await S.host.download(blob, (S.el.caption?.value || "").trim());
      say("");
      return;
    }
    const stamp = new Date().toISOString().slice(0, 19).replace(/[:T]/g, "-");
    const a = h("a", { href: URL.createObjectURL(blob), download: `sketch-${stamp}.png` });
    document.body.append(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
    say("Downloaded.");
  }

  async function saveNote() {
    commitText();
    if (!S.dirty) {
      say("Draw something first.");
      return;
    }
    const caption = (S.el.caption?.value || "").trim() || `Sketch: ${new Date().toLocaleDateString()}`;
    say("Saving…");
    S.el.save.disabled = true;
    try {
      await S.host.save(await keptBlob(), caption);
      setDirty(false);
      if (S.el.caption) S.el.caption.value = "";
      growCaption();
      say("");
      finishClose();
    } catch (error) {
      const message = error?.message || "Couldn't save the sketch.";
      say(message, true);
      S.host.toast?.(message, true);
    } finally {
      S.el.save.disabled = false;
    }
  }

  // --- Open and close ----------------------------------------------------------------------------------------------

  function restorePrefs() {
    const p = S.host.prefs;
    const saved = p.get("colours", null);
    S.ink = parts.tint.read(saved?.ink) || S.ink;
    S.fill = parts.tint.read(saved?.fill) || S.fill;
    S.yours = parts.tint.restored(p.get("recent", []));
    S.size = Number(p.get("size", 4)) || 4;
    const cols = String(p.get("tools", "auto"));
    S.toolCols = TOOL_COLS.some(([id]) => id === cols) ? cols : "auto";
  }

  //: Opens the pad in `root` (built on the first open, and again only if the
  //: host changed), on a clean page. `options.image` puts a picture under the
  //: ink, `options.caption` fills the caption.
  function open(root, host = {}, options = {}) {
    const merged = { ...SKETCH_HOST_DEFAULTS, ...host, prefs: host.prefs || SKETCH_HOST_DEFAULTS.prefs, highlighter: { ...SKETCH_HOST_DEFAULTS.highlighter, ...(host.highlighter || {}) } };
    if (S.root !== root || S.hostRef !== host) {
      S.host = merged;
      S.hostRef = host;
      S.root = root;
      restorePrefs();
      build(root);
      viewportWatch?.observe(S.el.viewport);
    }
    S.open = true;
    reset();
    if (S.el.caption) S.el.caption.value = options.caption || "";
    growCaption();
    if (options.image) openPicture(options.image);
    else if (!options.caption && S.host.hold?.take) takeKept();
    S.el.viewport.focus({ preventScroll: true });
    fitChrome();
  }

  //: A picture handed in at the start. A saved sketch opens as the page it was; any other goes under the ink on the page
  //: nearest its own shape. Either way nothing is there to save until something is drawn.
  async function openPicture(file) {
    const kept = ink.readPng(new Uint8Array(await file.arrayBuffer()));
    const doc = kept && await ink.unpack(kept, load);
    if (doc) return startOn(doc);
    return withPicture(file, (under) => {
      const { w, h: height } = parts.pages.sizeFor(under.width, under.height);
      startOn({ ...S.doc, w, h: height, under });
    });
  }

  function startOn(doc) {
    S.doc = doc;
    S.undo = [];
    S.redo = [];
    render();
    showHistory();
    setDirty(false);
    fit();
  }

  function reset() {
    S.drag = null;
    S.poly = null;
    S.sel = null;
    S.keepPicked = false;
    S.touches = new Map();
    S.pinch = null;
    //: The empty rings a removal left close up when the pad opens again.
    S.yours = parts.tint.restored(S.yours.filter(Boolean));
    S.font = getComputedStyle(S.root).fontFamily || "sans-serif";
    dropText();
    pop.closeAll();
    startOn(page.fresh(S.el.viewport.clientWidth, S.el.viewport.clientHeight));
    clearPreview();
    setTool("pencil");
    S.well = "ink";
    setMode(S.mode);
    setSize(S.size);
    colour.paintYours();
    inHand();
    say("");
    refreshRove();
    S.root.querySelector("#sketch-help")?.classList.add("hidden");
  }

  //: Asks before throwing away a drawing. Resolves true when the pad closed.
  async function requestClose() {
    if (!S.open) return true;
    commitText();
    if (S.dirty && !(await S.host.confirm("Close without saving your sketch?", { confirmLabel: "Discard sketch", cancelLabel: "Keep drawing" }))) return false;
    finishClose();
    return true;
  }

  function finishClose() {
    S.open = false;
    S.host.prefs.set("size", S.size);
    S.host.close?.();
  }

  //: What the parts are handed: the state, the pad's own ways of building and saying, and the page's one way to change.
  const P = {
    S, h, icon, iconButton, say, change, render, env, canvas, paintInk, clearPreview, inHand, setTool, setSize, setMode, showBox, setImage, addPicture, pop,
    rove: () => refreshRove(),
    inked(hex) {
      if (!S.text) return;
      S.text.c = hex;
      placeText();
    },
  };

  document.addEventListener("keydown", onKey, true);
  document.addEventListener("visibilitychange", () => document.hidden && S.keeping && keepNow());
  document.addEventListener("pointerdown", (e) => S.open && pop.outside(e), true);
  //: Copy, cut and paste belong to the pad while its page has the focus, never to a field in it.
  for (const [type, run] of [["copy", (e) => select.copy(e, false)], ["cut", (e) => select.copy(e, true)], ["paste", (e) => select.paste(e)]]) {
    document.addEventListener(type, (e) => {
      const at = document.activeElement;
      if (S.open && !typingIn(at) && (at === document.body || S.root.contains(at))) run(e);
    });
  }
  for (const query of [FOLD, PHONE]) {
    query?.addEventListener?.("change", () => {
      if (!S.root) return;
      S.tight = 0;
      arrange();
      fitChrome();
    });
  }
  //: The viewport, not the window: the bar can rewrap after the pad opens
  //: (the icon font arriving, a phone turning), which moves the page without
  //: a window resize, and the fit and the pointer's box then went stale
  //: (measured at 390: a refit read 35% against 34% at open, and the
  //: pointer was 5px off).
  const viewportWatch = typeof ResizeObserver === "function" ? new ResizeObserver(() => {
    S.rect = null;
    //: Never under a stroke: the page would move away from the pen.
    if (S.drag) S.refit = true;
    else if (S.open && S.fitted) fit();
    if (S.open) pop.place();
    setTimeout(fitChrome);
  }) : null;
  window.SketchPad = {
    open,
    requestClose,
    setImage,
    isOpen: () => S.open,
    isDirty: () => S.dirty,
    //: For tests and sweeps: the pure helpers and the live state.
    _geometry: ink,
    _state: S,
    _render: render,
  };
})();
