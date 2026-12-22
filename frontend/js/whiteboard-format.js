// whiteboard-format.js: the board's Format panel (2026-10-05, the features
// audit's controls redesign, section 9.2 item 3; WHITEBOARD_PLAN decision 19).
//
// **Why a panel.** The context bar is the quick bar: at most seven controls
// per kind (decision 11), the ones a person reaches for while working. The
// long tail (a number for where a thing is and how big, its angle, a flip,
// how see-through it is, a shadow, the text in a shape, where a connector's
// label sits) had nowhere to go but more popovers. draw.io keeps all of it
// in one docked Format panel with three tabs, and so does this: Style, Text
// and Arrange, on the board's right edge, hidden until asked for (the "..."
//
// **One change, one undo step.** Every field writes through `wbFmtApply`,
// shapes is one Ctrl+Z.
//
// **The arrange buttons are the command table's** (`WB_COMMANDS`,
// whiteboard-commands.js): order, align, distribute, same size, group and
// the menus' and cannot drift.
//
// Loaded in the Library bundle after whiteboard-commands.js (`LAZY_MODULES`,
// app.js); its top level declares and wires, everything else is read at call
// time.

(() => {
  window.WbFormatKit = window.WbFormatKit || { state: {} };
  const kit = window.WbFormatKit;
  const WB_FMT_KEY = "wb-format";
  const WB_FMT_TABS = ["style", "text", "arrange", "data"];

  //: What is selected, as `{kind, id, item, bbox}` rows: the multi-selection
  //: when there is one, else the one selected item.
  //: The Format panel's open tab and its queued sync.
  const wbFmtState = { sizeClip: null, fmtTab: "style", fmtSyncQueued: false, fmtLiveQueued: false, fmtFrameQueued: false, links: new Map() };

  function wbFmtEntries() {
    //: A selection of many keeps its connectors (which have no box: "Select all
    //: connectors" then a colour has to reach them), where the arrange maths in
    //: `wbSelectionEntries` leaves them out.
    if (wbMultiSelection.size) {
      return [...wbMultiSelection].map((key) => {
        const sep = key.indexOf(":");
        const kind = key.slice(0, sep), id = Number(key.slice(sep + 1));
        const item = wbFindItem(kind, id);
        return item ? { kind, id, item, bbox: wbItemBBox(kind, item) } : null;
      }).filter(Boolean);
    }
    if (!wbSelectedItem) return [];
    const item = wbFindItem(wbSelectedItem.kind, wbSelectedItem.id);
    //: A connector has no box of its own (its path is worked out from its
    //: ends), so it comes with none, and the geometry rows skip it.
    return item ? [{ kind: wbSelectedItem.kind, id: wbSelectedItem.id, item, bbox: wbItemBBox(wbSelectedItem.kind, item) }] : [];
  }
  //: A picture on a board is the board's own until asked for (L-whiteboard-129): the right-click Library row files it.
  wbFmtState.imageLibraryRow = (sub) => {
    if (!wbFmtEntries().some((e) => e.kind === "object" && e.item.kind === "image")) return;
    sub("Add to the image library", "Keep the selected pictures in the Library, searchable and captioned", () => wbFmtState.saveImagesToLibrary());
  };

  //: What one entry is, for the panel: which fields it shows.
  function wbFmtKind(entry) {
    if (entry.kind === "node") return "note";
    if (entry.kind === "object") {
      const k = entry.item.kind;
      if (WB_MAP_KINDS.has(k)) return "topic";
      return k === "text" || k === "image" || k === "frame" || k === "table" || k === "diagram" ? k : null;
    }
    let parsed = null;
    try {
      parsed = JSON.parse(entry.item.data);
    } catch {
      return null;
    }
    if (String(parsed?.type || "").startsWith("link-")) return wbLinkTakesLabel(entry.item, parsed) ? "link" : null;
    if (typeof parsed?.d !== "string") return null;
    //: Ends first (the 22-10 bug doc): a filled end mark closes its own
    //: subpath with a Z, which `wbShapeLabelKind` read as a closed shape, so a
    //: line given an End mark became a "shape" here, lost its Start and End
    //: rows, and could not be turned back into a plain line.
    if (wbSketchTakesCaps(parsed)) return "arrow";
    if (wbShapeLabelKind(parsed)) return "shape";
    return "line";
  }

  //: The fields each kind takes, by the `data-fmt` names in index.html.
  const WB_FMT_FIELDS = {
    shape: ["stroke", "strokealpha", "width", "dash", "fill", "alpha", "shadow", "shadowset", "rough", "text", "fit", "geometry", "flip", "style-lib", "props", "tags", "rawstyle", "pattern", "round", "linestyle", "flow", "fillstyle", "fillalpha", "gradient", "tip", "shapelabel", "ports", "glass", "fillimg", "tshadow"],
    line: ["stroke", "strokealpha", "width", "dash", "alpha", "shadow", "shadowset", "rough", "geometry", "flip", "style-lib", "props", "tags", "rawstyle", "pattern", "round", "linestyle", "flow", "tip"],
    //: A straight line or arrow: a line that takes ends.
    arrow: ["stroke", "strokealpha", "width", "dash", "caps", "alpha", "shadow", "shadowset", "rough", "geometry", "flip", "style-lib", "props", "tags", "rawstyle", "pattern", "round", "linestyle", "flow", "tip"],
    link: ["stroke", "width", "dash", "alpha", "rough", "route", "edgeshape", "arrowbody", "arrowhead", "waypoints", "textpath", "jumps", "caps", "label-t", "linklook", "props", "tags", "rawstyle", "pattern", "round", "linestyle", "flow", "jumpsize", "gaps", "gapstart", "gapend", "tip", "loop", "label2", "label2-t"],
    text: ["stroke", "fill", "fillalpha", "alpha", "shadow", "shadowset", "radii", "pad", "fold", "text", "tshadow", "flip", "geometry", "angle", "style-lib", "props", "tags", "rawstyle"],
    image: ["alpha", "shadow", "shadowset", "radii", "imageborder", "crop", "trim", "cropbox", "pixels", "replace", "alt", "flip", "geometry", "angle", "props", "tags"],
    frame: ["alpha", "pad", "stack", "collapse", "flip", "geometry", "props", "tags"],
    table: ["alpha", "shadow", "shadowset", "radii", "tableheader", "stripes", "geometry", "props", "tags"],
    note: ["geometry", "angle"],
    //: A Mermaid diagram object: the fill and the line it draws with (INBOX 1486).
    diagram: ["fill", "fillalpha", "strokealpha"],
  };

  //: Where an item keeps the opacity of its fill and of its line: a drawn shape's
  //: own two numbers, a text box's and a diagram's `bg_alpha` and `line_alpha`.
  function wbFmtAlphaKeys(entry) {
    return entry.kind === "sketch" ? { fill: "fillOpacity", line: "opacity" } : { fill: "bg_alpha", line: "line_alpha" };
  }

  //: What an item needs first so a fill opacity means something: a shape or a
  //: text box with no fill is given one; a diagram always has its accent.
  function wbFmtFillFirst(entry) {
    const colour = document.getElementById("wb-fmt-fill")?.value || "#3355ff";
    if (entry.kind === "sketch") return wbFmtSketch(entry).fill ? {} : { fill: colour };
    const bg = entry.item.data?.bg;
    return entry.item.kind === "diagram" || (bg && bg !== "transparent") ? {} : { bg: colour };
  }

  //: Every share the panel sets with a slider: the item's opacity, its fill's (draw.io's "Fill opacity",
  //: PaintZ's fill toggle), its line's and its words', and where a connector's labels sit. The number beside
  //: the slider says it (value-field.js makes it a field to type in), and an opacity has the five presets.
  const WB_FMT_SLIDERS = { alpha: "alpha", fillalpha: "fillalpha", strokealpha: "strokealpha", inkalpha: "text", "label-t": "label-t", "label2-t": "label2-t" };
  const WB_FMT_PRESETS = [0, 25, 50, 75, 100];

  function wbFmtShowSlider(name, isMixed, value) {
    const slider = document.getElementById(`wb-fmt-${name}`);
    const out = document.getElementById(`wb-fmt-${name}-out`);
    if (slider && document.activeElement !== slider) slider.value = value;
    if (out) out.textContent = isMixed ? "Mixed" : `${value}%`;
    slider?.vfRefresh?.();
  }

  //: The presets are one menu behind a chevron at the end of the slider's line, where five buttons took a second line.
  function wbFmtPresetMenu(host) {
    const slider = document.getElementById(`wb-fmt-${host.dataset.alphaFor}`);
    const word = slider.getAttribute("aria-label");
    const menu = kebabMenu(
      WB_FMT_PRESETS.filter((pct) => pct >= Number(slider.min)).map((pct) => ({
        label: `${pct}%`,
        run: () => {
          slider.value = String(pct);
          for (const type of ["input", "change"]) slider.dispatchEvent(new Event(type, { bubbles: true }));
        },
      })),
      `${word}: choose`
    );
    menu.querySelector(":scope > .action-menu")?.classList.add("value-field-list");
    const opener = menu.querySelector(":scope > button");
    opener.title = "Choose a value";
    const caret = document.createElement("i");
    caret.className = "ph ph-caret-down";
    caret.setAttribute("aria-hidden", "true");
    opener.replaceChildren(caret);
    host.replaceWith(menu);
  }

  function wbFmtCanRound(entry) {
    if (entry.kind !== "sketch") return false;
    const parsed = wbFmtSketch(entry);
    if (typeof parsed.d === "string") return wbRoundedPathD(parsed.d, 1) !== parsed.d;
    return String(parsed.type || "").startsWith("link-") && wbLinkRouteName(parsed) === "elbow";
  }

  function wbFmtSketch(entry) {
    try {
      return JSON.parse(entry.item.data) || {};
    } catch {
      return {};
    }
  }

  //: A value read off the first entry that has it: what the field shows.
  function wbFmtValue(entry, field) {
    const kind = wbFmtKind(entry);
    const s = entry.kind === "sketch" ? wbFmtSketch(entry) : null;
    const o = entry.kind === "object" ? entry.item.data || {} : null;
    //: An arrow's ends are a sketch's caps; any other line's are the link's.
    const caps = () => (kind === "arrow" ? wbSketchCaps(s) : wbLinkCaps(s));
    switch (field) {
      case "stroke": return s ? s.color || "#888888" : (o.border_color && o.border_color !== "transparent" ? o.border_color : "#8888aa");
      case "width": return s?.width || 3;
      case "dash": return s?.dash || "solid";
      case "pattern": return s?.dashPattern || "";
      case "round": return Number(s?.round) || 0;
      case "linestyle": return s?.curve ? "curved" : s?.round ? "rounded" : "sharp";
      case "crop": return o?.crop || "";
      case "alt": return typeof o?.alt === "string" ? o.alt : "";
      case "ibcolor": return o?.border_color && o.border_color !== "transparent" ? o.border_color : "#333333";
      case "ibwidth": return o?.border_width || "";
      case "turn": return Number(o?.turn) || 0;
      case "flipx": return o?.flip_x === true;
      case "flipy": return o?.flip_y === true;
      case "grey": return o?.grey === true;
      case "bright": return Number.isInteger(o?.bright) ? o.bright : "";
      case "contrast": return Number.isInteger(o?.contrast) ? o.contrast : "";
      case "trim0": case "trim1": case "trim2": case "trim3": return o?.trim?.[Number(field[4])] || "";
      case "flow": return Boolean(s?.flow);
      case "fillstyle": return WB_FILL_STYLES.includes(s?.fillStyle) ? s.fillStyle : "solid";
      case "gradient": return wbHexColour(s?.gradient?.to) || "#ffffff";
      case "gradient-dir": return s?.gradient && wbHexColour(s.gradient.to) && (s.gradient.dir === "radial" || wbGradientVector(s.gradient.dir)) ? s.gradient.dir : "none";
      case "fill-on": return kit.wbColour.fillIsOn(s ? "sketch" : kind === "diagram" ? "diagram" : "object", s || o);
      case "fill": return s ? s.fill || "#3355ff" : kind === "diagram" ? wbDiagramFillColour(o) : (o.bg && o.bg !== "transparent" ? o.bg : "#ffffff");
      case "alpha": return Math.round(((s ? s.alpha : o?.alpha) ?? 1) * 100);
      case "shadow": return Boolean(s ? s.shadow : o?.shadow);
      case "tshadow": case "glass": case "fillimg": return wbFmtState.effects?.value(entry, field) ?? null;
      //: Empty (not 0) when the item set none, so the field shows the default as a placeholder.
      case "shx": return (s || o)?.shadow_x ?? "";
      case "shy": return (s || o)?.shadow_y ?? "";
      case "shb": return (s || o)?.shadow_blur ?? "";
      case "r0": case "r1": case "r2": case "r3": return o?.radii?.[Number(field[1])] ?? "";
      case "pad": return o?.pad ?? "";
      case "rough": return wbDrawsRough(s, false);
      case "route": return wbLinkRouteName(s);
      case "jumps": return WB_JUMP_STYLES.includes(s?.jumps) ? s.jumps : "none";
      case "edgeshape": return wbFmtState.shapeMore?.CONNECTOR_SHAPES.includes(s?.shape) ? s.shape : "line";
      case "textpath": return Boolean(s?.label_path);
      //: Empty for "automatic", so the field shows its placeholder.
      case "jumpsize": return s?.jumpSize != null && s.jumpSize !== "" ? wbJumpSize(s) : "";
      case "waypoints": return wbFmtState.shapeMore?.waypointsText(s?.points) || "";
      case "arrowbody": return Number(s?.arrowBody) > 0 ? Number(s.arrowBody) : "";
      case "arrowhead": return Number(s?.arrowHead) > 0 ? Number(s.arrowHead) : "";
      case "tip": return typeof s?.tip === "string" ? s.tip : "";
      case "gapstart": return wbLinkGap(s)?.start || 0;
      case "gapend": return wbLinkGap(s)?.end || 0;
      case "startcap": return caps().startCap;
      case "endcap": return caps().endCap;
      case "startsize": return caps().startSize || "m";
      case "endsize": return caps().endSize || "m";
      case "label-t": return Math.round(wbLinkLabelT(s) * 100);
      case "label2": return typeof s?.label2 === "string" ? s.label2 : "";
      case "label2-t": return Math.round(wbFmtState.drawMore.label2T(s) * 100);
      case "lsize": return Number(s?.label_size) || 16;
      case "lcolor": return s?.label_color || "#1f2430";
      case "lbold": return Boolean(s?.label_bold);
      case "lchip": return Boolean(s?.label_chip);
      case "size": return kind === "shape" ? s.label_size || 16 : o.font_size || 16;
      case "bold": return Boolean(kind === "shape" ? s.label_bold : o.bold);
      case "italic": return Boolean(kind === "shape" ? s.label_italic : o.italic);
      case "underline": return Boolean(kind === "shape" ? s.label_underline : o.underline);
      case "strike": return Boolean(kind === "shape" ? s.label_strike : o.strike);
      case "fit": return Boolean(s?.label_fit);
      case "font": return (kind === "shape" ? s.label_font : o.font_family) || "default";
      case "align": return (kind === "shape" ? s.label_align : o.align) || (kind === "shape" ? "center" : "left");
      //: Words in a shape sit in its middle and a text box's at its top unless
      //: told otherwise (the owner, 2026-10-10: "there's no way to vertically
      //: centre text").
      case "valign": return (kind === "shape" ? s.label_valign : o.valign) || (kind === "shape" ? "middle" : "top");
      case "ink": return (kind === "shape" ? s.label_color : o.color) || "#1f2430";
      case "lh": return (kind === "shape" ? s.label_lh : o.line_height) || "";
      case "ls": return (kind === "shape" ? s.label_ls : o.letter_spacing) || "";
      case "dir": return (kind === "shape" ? s.label_dir : o.text_dir) || "";
      case "inkalpha": return Math.round(((kind === "shape" ? s.label_alpha : o.text_alpha) ?? 1) * 100);
      case "fillalpha": return Math.round((s ? s.fillOpacity ?? 1 : o?.bg_alpha ?? (kind === "diagram" ? wbDiagramFillShare() : 1)) * 100);
      case "strokealpha": return Math.round(((s ? s.opacity : o?.line_alpha) ?? 1) * 100);
      default: return null;
    }
  }

  //: **One edit to every selected item that takes it, as one undo step.**
  //: `patch(entry, kind)` returns a partial for a sketch's data, an object's
  //: data, or `{row: {...}}` for a row's own columns; null skips the entry.
  async function wbFmtApply(field, patch, said) {
    //: One apply at a time (INBOX 1685): a pasted rgba() sets the colour and then
    //: the opacity, and the second must read what the first saved, not the data
    //: from before it.
    const run = async () => {
      const entries = wbFmtEntries().filter((e) => !wbIsLocked(e.kind, e.item));
      if (!entries.length) return;
      await wbRecordGesture(async () => {
        //: Rows and objects are saved together at the end, in one request (perf
        //: 1031 row 20); a drawn shape still saves as it is changed.
        const saves = [];
        for (const entry of entries) {
          const kind = wbFmtKind(entry);
          if (!kind || !(WB_FMT_FIELDS[kind] || []).includes(field)) continue;
          const partial = patch(entry, kind);
          if (!partial) continue;
          if (entry.kind === "sketch") {
            if (wbSketchSetProps(entry.item, partial)) saves.push({ kind: "sketch", item: entry.item });
          } else if (partial.row) {
            Object.assign(entry.item, partial.row);
            saves.push({ kind: entry.kind, item: entry.item });
          } else if (entry.kind === "object") {
            entry.item.data = { ...entry.item.data, ...partial };
            for (const [key, value] of Object.entries(partial)) if (value === undefined) delete entry.item.data[key];
            saves.push({ kind: "object", item: entry.item });
          }
        }
        await wbSaveMany(saves);
      });
      wbScheduleRender();
      if (said) wbAnnounce(said);
      wbFormatSyncSoon();
    };
    const turn = (wbFmtState.applyChain || Promise.resolve()).then(run);
    wbFmtState.applyChain = turn.catch((err) => console.error("format apply", err));
    return turn;
  }

  //: The selection's box, in board units: one item's, or the whole set's.
  function wbFmtBox(entries) {
    entries = entries.filter((e) => e.bbox);
    if (!entries.length) return null;
    return {
      minX: Math.min(...entries.map((e) => e.bbox.minX)),
      minY: Math.min(...entries.map((e) => e.bbox.minY)),
      maxX: Math.max(...entries.map((e) => e.bbox.maxX)),
      maxY: Math.max(...entries.map((e) => e.bbox.maxY)),
    };
  }

  //: X and Y move the selection to the number; W and H size one item to it.
  //: The W/H link, remembered per selection: `{ratio}` is width over height at
  //: the moment it was switched on, so editing one side scales the other by
  //: that ratio rather than by whatever the box has drifted to.
  function wbFmtLinkKey(entries) {
    return entries.map((e) => `${e.kind}:${e.id}`).sort().join(",");
  }

  function wbFmtLinkRatio(entries) {
    const stored = wbFmtState.links.get(wbFmtLinkKey(entries))?.ratio;
    if (stored) return stored;
    //: A shape that keeps its proportions as a property carries its link with
    //: it: the ratio is the one it has now.
    const [only] = entries;
    if (entries.length === 1 && only.bbox && wbKeepsRatio(only.kind, only.item)) {
      const h = only.bbox.maxY - only.bbox.minY;
      return h > 0 ? (only.bbox.maxX - only.bbox.minX) / h : 0;
    }
    return 0;
  }

  function wbFmtToggleLink() {
    const entries = wbFmtEntries();
    const box = wbFmtBox(entries);
    if (!box) return;
    const key = wbFmtLinkKey(entries);
    //: One object or drawn shape: the link is its own saved property, so the
    //: corner handles keep the ratio too, without Shift.
    const [only] = entries;
    if (entries.length === 1 && (only.kind === "object" || only.kind === "sketch")) {
      wbFmtState.links.delete(key);
      wbSetKeepRatio(only.kind, only.item, !wbKeepsRatio(only.kind, only.item)).then(wbFmtShowLink);
      return;
    }
    if (wbFmtState.links.has(key)) wbFmtState.links.delete(key);
    else if (box.maxY > box.minY) wbFmtState.links.set(key, { ratio: (box.maxX - box.minX) / (box.maxY - box.minY) });
    wbFmtShowLink();
  }

  function wbFmtShowLink() {
    const button = document.getElementById("wb-fmt-link");
    if (!button) return;
    button.setAttribute("aria-pressed", wbFmtLinkRatio(wbFmtEntries()) ? "true" : "false");
  }

  //: One axis of the selection sized to a number: one item by its own size,
  //: several (a group) as one box about its top left.
  async function wbFmtSizeAxis(axis, target) {
    const entries = wbFmtEntries().filter((e) => !wbIsLocked(e.kind, e.item));
    const box = wbFmtBox(entries);
    if (!entries.length || !box) return;
    const was = axis === "w" ? box.maxX - box.minX : box.maxY - box.minY;
    if (was > 0 && target > 0 && Math.abs(was - target) >= 0.5) wbFmtState.keys?.record({ kind: "scale", axis, factor: target / was });
    if (entries.length !== 1) {
      await wbFmtScaleSelection(entries, box, axis, target);
      return;
    }
    const [e] = entries;
    if (!e.bbox) return;
    const dim = axis === "w" ? "width" : "height";
    const size = axis === "w" ? e.bbox.maxX - e.bbox.minX : e.bbox.maxY - e.bbox.minY;
    const rows = [];
    if (size > 0 && Math.abs(size - target) >= 0.5) wbSizeItemTo(e, dim, target, target / size, rows);
    await wbSaveMany(rows);
  }

  //: X and Y move the selection to the number; W and H size one item to it.
  async function wbFmtGeometry(axis, value) {
    const entries = wbFmtEntries().filter((e) => !wbIsLocked(e.kind, e.item));
    if (!entries.length || !Number.isFinite(value)) return;
    const box = wbFmtBox(entries);
    if (!box) return;
    await wbRecordGesture(async () => {
      if (axis === "x" || axis === "y") {
        const dx = axis === "x" ? value - box.minX : 0;
        const dy = axis === "y" ? value - box.minY : 0;
        if (!dx && !dy) return;
        const rows = [];
        for (const e of entries) if (wbFmtKind(e) !== "link") wbMoveItemBy(e.kind, e.id, e.item, dx, dy, rows);
        await wbSaveMany(rows);
        return;
      }
      const target = Math.max(8, value);
      //: Several items (a group): the set is sized as one box about its top
      //: left, each member scaling with it (B29: "I cant widen objects on one
      //: axis when grouped").
      await wbFmtSizeAxis(axis, target);
      const ratio = wbFmtLinkRatio(wbFmtEntries());
      if (ratio) await wbFmtSizeAxis(axis === "w" ? "h" : "w", Math.max(8, axis === "w" ? target / ratio : target * ratio));
    });
    wbScheduleRender();
    wbAnnounce(`${{ x: "X", y: "Y", w: "Width", h: "Height" }[axis]} ${Math.round(value)}.`);
    wbFormatSyncSoon();
  }

  //: **A size preset** (draw.io's Arrange tab, INBOX 1510(a)): the height
  //: set from the width to a common ratio, one undo step, and a kept ratio
  //: moves to the new one so a later W or H change keeps it. The menu goes
  //: back to its prompt: a preset is an action, not a state.
  async function wbFmtAspect(ratio) {
    const select = document.getElementById("wb-fmt-aspect");
    const name = select?.selectedOptions?.[0]?.textContent || "chosen";
    if (select) select.value = "";
    const entries = wbFmtEntries().filter((e) => !wbIsLocked(e.kind, e.item));
    const box = wbFmtBox(entries);
    if (!(ratio > 0) || !box) return;
    const key = wbFmtLinkKey(entries);
    const kept = wbFmtState.links.has(key);
    wbFmtState.links.delete(key);
    await wbRecordGesture(() => wbFmtSizeAxis("h", Math.max(8, Math.round((box.maxX - box.minX) / ratio))));
    if (kept) wbFmtState.links.set(key, { ratio });
    wbScheduleRender();
    wbAnnounce(`Height set for ${name}.`);
    wbFormatSyncSoon();
  }

  //: One axis of a selection's box set to a number: every member's position
  //: on that axis and its size scale by the same factor about the box's top
  //: left, the arithmetic the group's own edge grips use. A connector follows
  //: its ends, so it is skipped.
  async function wbFmtScaleSelection(entries, box, axis, target) {
    const horizontal = axis === "w";
    const size = horizontal ? box.maxX - box.minX : box.maxY - box.minY;
    if (!(size > 0) || Math.abs(size - target) < 0.5) return;
    const f = target / size;
    const ax = box.minX, ay = box.minY;
    const saves = [];
    for (const e of entries) {
      if (wbFmtKind(e) === "link" || !e.bbox) continue;
      if (e.kind === "sketch") {
        const parsed = wbSketchParsedData(e.item);
        if (!parsed) continue;
        wbSketchSetD(e.item, wbTransformPathD(parsed.d, {
          sx: horizontal ? f : 1, sy: horizontal ? 1 : f, anchorX: ax, anchorY: ay,
        }));
        saves.push({ kind: "sketch", item: e.item });
        continue;
      }
      const item = e.item;
      if (horizontal) {
        item.x = Math.round(ax + ((item.x || 0) - ax) * f);
        item.width = Math.round(Math.max(WB_OBJECT_MIN_SIZE, (e.bbox.maxX - e.bbox.minX) * f));
      } else {
        item.y = Math.round(ay + ((item.y || 0) - ay) * f);
        item.height = Math.round(Math.max(WB_OBJECT_MIN_SIZE, (e.bbox.maxY - e.bbox.minY) * f));
      }
      saves.push({ kind: e.kind, item });
    }
    await wbSaveMany(saves);
  }

  //: A card, text box or picture turns about its centre (`rotation`). A drawn
  //: shape has its turn baked into its path and keeps its rotate grip.
  async function wbFmtAngle(value) {
    const angle = ((Math.round(value) % 360) + 360) % 360;
    await wbFmtApply("angle", () => ({ row: { rotation: angle || null } }), `Angle ${angle} degrees.`);
  }

  //: A flip mirrors a drawn path about its own centre. A picture or a sticky note flips itself and a frame mirrors what
  //: it holds (`wbFmtState.effects.flipObjects`, whiteboard-effects.js), in the same one gesture.
  async function wbFmtFlip(axis) {
    const open = wbFmtEntries().filter((e) => !wbIsLocked(e.kind, e.item));
    const entries = open.filter((e) => e.kind === "sketch");
    const objects = open.filter((e) => e.kind === "object");
    if (!entries.length && !objects.length) return;
    await wbRecordGesture(async () => {
      const rows = [];
      for (const e of entries) {
        const parsed = wbSketchParsedData(e.item);
        if (!parsed) continue;
        wbSketchSetD(e.item, wbTransformPathD(parsed.d, {
          sx: axis === "h" ? -1 : 1,
          sy: axis === "v" ? -1 : 1,
          anchorX: (e.bbox.minX + e.bbox.maxX) / 2,
          anchorY: (e.bbox.minY + e.bbox.maxY) / 2,
        }), parsed.turned ? (t) => -t : null);
        rows.push({ kind: "sketch", item: e.item });
      }
      rows.push(...(wbFmtState.effects?.flipObjects(axis, objects) ?? []));
      await wbSaveMany(rows);
    });
    wbScheduleRender();
    wbAnnounce(axis === "h" ? "Flipped left to right." : "Flipped top to bottom.");
  }

  //: A connector's line shape: curved, straight, elbow, entity relation or isometric (a straight link
  //: with `route: "elbow"`, `"er"` or `"iso"`, see `wbLinkRouteName`). Its bends go with it, as
  //: draw.io keeps an edge's waypoints across styles: every style takes them
  //: (wb-phase2 step 1), and an old link's single `bend` becomes one.
  async function wbSetLinkRoute(value) {
    await wbFmtApply("route", (entry) => {
      const parsed = wbFmtSketch(entry);
      if (wbLinkRouteName(parsed) === value) return null;
      const points = wbLinkWaypoints(parsed, wbResolveLinkEndpoints(parsed));
      return {
        type: value === "curved" ? "link-curved" : "link-straight",
        route: ["elbow", "er", "iso"].includes(value) ? value : undefined,
        points: points.length ? points.map((p) => ({ x: Math.round(p.x), y: Math.round(p.y) })) : undefined,
        bend: undefined,
      };
    }, `Line shape: ${value}.`);
  }

  //: (A method of `wbFmtState`, not a global of its own: the shared scope is counted.)
  //: A saved picture's caption as one muted line under it, on a board's picture or a map topic's (K18). Off until Show captions is pressed; the
  //: caption is read once per picture (`GET /media/meta`) and a picture still on the board only has none.
  wbFmtState.paintCaptions = function () {
    const show = prefs.get("wb-show-captions", null) === "1";
    if (!show && !wbFmtState.captionsDrawn) return;
    wbFmtState.captionsDrawn = show;
    const cache = wbFmtState.captions || (wbFmtState.captions = new Map());
    for (const o of wbState.objects || []) {
      //: A board picture, or a map topic that carries one.
      const url = (o.kind === "image" ? o.data?.url : WB_MAP_KINDS.has(o.kind) ? o.data?.image : "") || "";
      if (!url) continue;
      const el = wbInstances.query(`#wb-html-layer .wb-object[data-id="${o.id}"]`);
      if (!el) continue;
      let line = el.querySelector(":scope > .wb-object-caption");
      if (show && url && !cache.has(url)) {
        cache.set(url, "");
        apiJson(`/media/meta/${encodeURIComponent(url.split("/").pop())}`, { headers: authHeaders() })
          .then((meta) => {
            cache.set(url, meta.caption || "");
            wbFmtState.paintCaptions();
          })
          .catch(() => {});
      }
      const text = show ? cache.get(url) || "" : "";
      if (!text) {
        line?.remove();
        continue;
      }
      if (!line) {
        line = document.createElement("div");
        line.className = "wb-object-caption";
        el.append(line);
      }
      if (line.textContent !== text) line.textContent = text;
      line.style.color = wbDefaultInk("#000000");
    }
  };

  function wbFormatPanel() {
    return document.getElementById("wb-format");
  }

  function wbFormatIsOpen() {
    const panel = wbFormatPanel();
    return Boolean(panel && !panel.classList.contains("hidden"));
  }

  function wbFormatOpen(tab = null, { focus = true } = {}) {
    const panel = wbFormatPanel();
    if (!panel) return;
    if (tab && WB_FMT_TABS.includes(tab)) wbFmtState.fmtTab = tab;
    panel.classList.remove("hidden");
    try {
      prefs.set(WB_FMT_KEY, "1");
    } catch {
      /* a private window: the panel still opens, it is just not remembered */
    }
    wbFmtMarkButton(true);
    wbFormatSync();
    if (focus) wbFmtFocusIn(panel);
  }

  //: The tab, or with nothing selected (no tabs) the first control of what the panel does show.
  function wbFmtFocusIn(panel) {
    const seen = (el) => el.getClientRects().length > 0;
    const tab = panel.querySelector('[data-format-tab][aria-selected="true"]');
    const first = tab && seen(tab) ? tab : [...panel.querySelectorAll("#wb-format-body :is(button, input, select)")].find(seen);
    (first || document.getElementById("wb-format-close"))?.focus();
  }

  function wbFormatClose({ restoreFocus = true } = {}) {
    const panel = wbFormatPanel();
    if (!panel || panel.classList.contains("hidden")) return;
    const hadFocus = panel.contains(document.activeElement);
    panel.classList.add("hidden");
    wbFmtMarkButton(false);
    try {
      prefs.remove(WB_FMT_KEY);
    } catch {
      /* nothing to forget */
    }
    if (restoreFocus && hadFocus) wbInstances.container()?.focus({ preventScroll: true });
  }

  //: The top bar's Format button mirrors the panel, as Library's does.
  function wbFmtMarkButton(on) {
    const btn = document.getElementById("wb-format-btn");
    if (!btn) return;
    btn.classList.toggle("is-on", on);
    btn.setAttribute("aria-pressed", String(on));
  }

  function wbFormatToggle(tab = null) {
    if (wbFormatIsOpen() && (!tab || tab === wbFmtState.fmtTab)) wbFormatClose();
    else wbFormatOpen(tab);
  }

  //: Coalesced: a selection change fires the context bar several times in a
  //: frame, and the panel is read once.
  function wbFormatSyncSoon() {
    if (wbFmtState.fmtSyncQueued || !wbFormatIsOpen()) return;
    wbFmtState.fmtSyncQueued = true;
    wbFmtFrameSoon();
  }

  //: The panel's one frame callback: the full read and the four live numbers
  //: below share it (a second `requestAnimationFrame` was a second wake source).
  function wbFmtFrameSoon() {
    if (wbFmtState.fmtFrameQueued) return;
    wbFmtState.fmtFrameQueued = true;
    requestAnimationFrame(() => {
      wbFmtState.fmtFrameQueued = false;
      //: Both flags drop first so a throw in a read cannot leave one stuck.
      const full = wbFmtState.fmtSyncQueued;
      const live = wbFmtState.fmtLiveQueued;
      wbFmtState.fmtSyncQueued = false;
      wbFmtState.fmtLiveQueued = false;
      //: The full read also writes x, y, w and h, so it covers the live one.
      if (full) wbFormatSync();
      else if (live) wbFormatLiveRead();
    });
  }

  //: The panel, read off the selection: which tab, which rows, what values.
  //: One field showing a value, or that the selection holds several: a
  //: colour striped and titled, a list reading Mixed (a hidden option, so it
  //: is never offered), a number empty with Mixed as its hint. Picking or
  //: typing a value sets it on every selected item.
  function wbFmtShowMixed(el, isMixed, value) {
    if (el.type === "color") {
      el.value = value;
      el.classList.toggle("wb-mixed", isMixed);
      el.dataset.title ??= el.title;
      el.title = isMixed ? `${el.dataset.title}: mixed` : el.dataset.title;
    } else if (el.tagName === "SELECT") {
      let option = el.querySelector("option[data-mixed]");
      if (isMixed && !option) {
        option = document.createElement("option");
        option.value = "";
        option.hidden = true;
        option.dataset.mixed = "true";
        option.textContent = "Mixed";
        el.append(option);
      }
      el.value = isMixed ? "" : value;
    } else if (el.type === "number" || el.type === "text") {
      //: The field's own hint (Jump size's "Auto", the tooltip's words) comes
      //: back when the selection stops being mixed.
      el.dataset.hint ??= el.placeholder;
      el.value = isMixed ? "" : value;
      el.placeholder = isMixed ? "Mixed" : el.dataset.hint;
    } else {
      el.value = value;
    }
  }

  //: A group's head shows while one of its rows does (INBOX 1510(a)): a
  //: line's Style tab has no Fill head over nothing. So does its More fold, and
  //: so does its part of the panel's one help popover.
  const WB_FMT_LIVE = "[data-fmt]:not([hidden]), .wb-fmt-commands:not([hidden])";
  function wbFmtShowGroups(panel) {
    for (const group of panel.querySelectorAll("[data-format-panel] .wb-fmt-group")) {
      group.hidden = !group.querySelector(WB_FMT_LIVE);
      for (const fold of group.querySelectorAll(".wb-fmt-more")) fold.hidden = !fold.querySelector(WB_FMT_LIVE);
    }
    for (const group of panel.querySelectorAll(".wb-fmt-group")) {
      const help = document.getElementById(`wb-fmt-help-${group.dataset.fmtGroup}`);
      if (help) help.hidden = group.hidden || Boolean(group.closest(".wb-fmt-section")?.hidden);
    }
    const button = document.getElementById("wb-format-help");
    if (button) button.hidden = ![...document.querySelectorAll("[data-fmt-help]")].some((part) => !part.hidden);
  }

  //: **Only the tabs with something in them** (a board with nothing selected has none, a picture has no Text):
  //: the wanted tab stays wanted (`fmtTab`), so it comes back with the next selection that has it; the first one
  //: with rows stands in. With one tab or none there is nothing to choose, and the row of tabs goes too.
  function wbFmtShowTabs(panel, fields, live) {
    const has = (tab) => live && (tab === "arrange" || [...panel.querySelectorAll(`[data-format-panel="${tab}"] [data-fmt]`)].some((row) => fields.has(row.dataset.fmt)));
    const tabs = WB_FMT_TABS.filter(has);
    const shown = tabs.includes(wbFmtState.fmtTab) ? wbFmtState.fmtTab : tabs[0] || null;
    for (const tab of panel.querySelectorAll("[data-format-tab]")) {
      const on = tab.dataset.formatTab === shown;
      tab.hidden = !tabs.includes(tab.dataset.formatTab);
      tab.setAttribute("aria-selected", String(on));
      tab.tabIndex = on ? 0 : -1;
    }
    document.getElementById("wb-format-tabs").hidden = tabs.length < 2;
    document.getElementById("wb-format-body")?.setAttribute("aria-labelledby", tabs.length > 1 ? `wb-format-tab-${shown}` : "wb-format-title");
    for (const section of panel.querySelectorAll("[data-format-panel]")) section.hidden = section.dataset.formatPanel !== shown;
    wbFmtState.fmtShown = shown;
  }

  //: **A row that needs another one on is offered when it is**: a fill's opacity, hatching and fade once there is a
  //: fill, a shadow's offset once there is a shadow, and so on. Any selected item that has it keeps the row.
  function wbFmtDropIdle(fields, sharing) {
    const any = (field, is = Boolean) => sharing.some((entry) => is(wbFmtValue(entry, field)));
    const idle = (on, ...names) => on || names.forEach((name) => fields.delete(name));
    //: A fill slid down to 0 reads as off but keeps its colour: its slider stays, or it would go from under the hand.
    if (fields.has("fill")) idle(sharing.some((entry) => !Object.keys(wbFmtFillFirst(entry)).length), "fillalpha");
    if (fields.has("fill")) idle(any("fill-on"), "fillstyle", "gradient");
    if (fields.has("shadow")) idle(any("shadow"), "shadowset");
    if (fields.has("linestyle")) idle(any("linestyle", (v) => v === "rounded"), "round");
    if (fields.has("jumps")) idle(any("jumps", (v) => v && v !== "none"), "jumpsize");
    if (fields.has("edgeshape")) idle(any("edgeshape", (v) => v === "block" || v === "flex"), "arrowbody", "arrowhead");
    if (fields.has("label2")) idle(any("label2"), "label2-t");
  }

  function wbFormatSync() {
    const panel = wbFormatPanel();
    if (!panel || panel.classList.contains("hidden")) return;
    //: The crop box belongs to the one picture it was opened on: another selection, or a repaint that
    //: dropped its element, ends it.
    const cropping = wbFmtState.cropEdit;
    if (cropping && (wbFmtEntries().length !== 1 || wbFmtEntries()[0].id !== cropping.id || !document.querySelector(".wb-crop-frame"))) cropping.close();
    const entries = wbFmtEntries();
    const kinds = new Set(entries.map(wbFmtKind).filter(Boolean));
    //: **What the selection shares** (the owner, 2026-10-11: "if I highlight
    //: and select multiple objects, cna I cnahge the properties they share"):
    //: a row shows when every selected kind takes it, so a shape and a line
    //: show line colour, width and pattern but no fill. Position and size are
    //: the selection's box, so they show while anything has one.
    const fieldSets = [...kinds].map((k) => new Set(WB_FMT_FIELDS[k] || []));
    const fields = new Set(fieldSets.length ? [...fieldSets[0]].filter((f) => fieldSets.every((s) => s.has(f))) : []);
    if (fieldSets.some((s) => s.has("geometry"))) fields.add("geometry");
    //: The folded corner is a sticky note's, not a plain text box's.
    if (!entries.some((e) => e.kind === "object" && wbIsSticky(e.item))) fields.delete("fold");
    //: The Corners row is for a path of straight sides; an ellipse has none.
    if (fields.has("round") && !entries.some(wbFmtCanRound)) {
      fields.delete("round");
      fields.delete("linestyle");
    }
    wbFmtDropIdle(fields, entries.filter((e) => wbFmtKind(e) && wbFmtKind(e) !== "topic"));
    const map = wbIsMap() || kinds.has("topic");
    const boardStyle = document.getElementById("wb-board-style");
    if (boardStyle) wbFmtState.board.show(boardStyle, !entries.length && !map);
    const boardOptions = document.getElementById("wb-board-options");
    if (boardOptions) boardOptions.hidden = entries.length > 0 || map;
    const empty = document.getElementById("wb-format-empty");
    if (empty) {
      empty.hidden = Boolean(entries.length) && !map;
      empty.textContent = map
        ? "A topic is styled from its ring: right-click it, or press Shift+F10."
        : "Select something on the board to format it.";
    }
    wbFmtShowTabs(panel, fields, entries.length > 0 && !map);
    for (const row of panel.querySelectorAll("[data-fmt]")) row.hidden = map || !fields.has(row.dataset.fmt);
    const arrange = document.getElementById("wb-format-commands");
    if (arrange) {
      arrange.hidden = !entries.length || map;
      wbSyncCommandRows(arrange);
      //: One item has nothing to line up with: a row whose every button is greyed is not drawn.
      for (const row of arrange.children) row.hidden = !row.querySelector('[aria-disabled="false"]');
    }
    if (fields.has("props")) wbFmtSyncProps(entries);
    wbFmtState.structure?.sync(entries);
    if (fields.has("rawstyle")) wbFmtState.raw.sync(entries);
    wbFmtState.drawMore?.syncLoopRow(fields, entries);
    wbFmtState.drawMore?.syncPortsRow(fields, entries);
    wbFmtShowGroups(panel);
    const first = entries.find((e) => wbFmtKind(e) && wbFmtKind(e) !== "topic");
    if (!first) return;
    const set = (id, value, prop = "value") => {
      const el = document.getElementById(id);
      if (el && document.activeElement !== el) el[prop] = value;
    };
    const takes = fields;
    //: A value the selection does not agree on says Mixed rather than
    //: showing the first item's as if it were everyone's.
    const sharing = entries.filter((e) => wbFmtKind(e) && wbFmtKind(e) !== "topic");
    const mixed = (field) => new Set(sharing.map((e) => JSON.stringify(wbFmtValue(e, field)))).size > 1;
    //: The line round a shape, a box, a picture or a table is its border, and says so.
    const bordered = [...kinds].every((k) => k === "shape" || k === "text" || k === "image" || k === "table");
    const boxWord = document.getElementById("wb-fmt-box-word");
    if (boxWord) boxWord.textContent = kinds.has("frame") ? "Frame" : "Box";
    const strokeWord = document.getElementById("wb-fmt-stroke-word");
    if (strokeWord) strokeWord.textContent = bordered ? "Border" : "Line";
    const strokeField = document.getElementById("wb-fmt-stroke");
    if (strokeField) {
      strokeField.setAttribute("aria-label", bordered ? "Border colour" : "Line colour");
      strokeField.dataset.title = bordered ? "Border colour" : "Line colour";
    }
    for (const [id, field, row] of [
      ["wb-fmt-stroke", "stroke", "stroke"], ["wb-fmt-width", "width", "width"], ["wb-fmt-dash", "dash", "dash"],
      ["wb-fmt-fill", "fill", "fill"], ["wb-fmt-route", "route", "route"], ["wb-fmt-edgeshape", "edgeshape", "edgeshape"], ["wb-fmt-jumps", "jumps", "jumps"], ["wb-fmt-startcap", "startcap", "caps"],
      ["wb-fmt-fillstyle", "fillstyle", "fillstyle"], ["wb-fmt-gradient-dir", "gradient-dir", "gradient"], ["wb-fmt-gradient", "gradient", "gradient"],
      ["wb-fmt-waypoints", "waypoints", "waypoints"], ["wb-fmt-arrowbody", "arrowbody", "arrowbody"], ["wb-fmt-arrowhead", "arrowhead", "arrowhead"], ["wb-fmt-jumpsize", "jumpsize", "jumpsize"], ["wb-fmt-gapstart", "gapstart", "gapstart"], ["wb-fmt-gapend", "gapend", "gapend"], ["wb-fmt-tip", "tip", "tip"], ["wb-fmt-label2", "label2", "label2"],
      ["wb-fmt-pattern", "pattern", "pattern"], ["wb-fmt-round", "round", "round"], ["wb-fmt-linestyle", "linestyle", "linestyle"], ["wb-fmt-crop", "crop", "crop"], ["wb-fmt-alt", "alt", "alt"], ["wb-fmt-endcap", "endcap", "caps"], ["wb-fmt-startsize", "startsize", "caps"], ["wb-fmt-endsize", "endsize", "caps"], ["wb-fmt-lsize", "lsize", "linklook"], ["wb-fmt-lcolor", "lcolor", "linklook"], ["wb-fmt-size", "size", "text"],
      ["wb-fmt-shx", "shx", "shadowset"], ["wb-fmt-shy", "shy", "shadowset"], ["wb-fmt-shb", "shb", "shadowset"], ["wb-fmt-pad", "pad", "pad"],
      ["wb-fmt-bright", "bright", "pixels"], ["wb-fmt-contrast", "contrast", "pixels"], ["wb-fmt-trim0", "trim0", "trim"], ["wb-fmt-trim1", "trim1", "trim"], ["wb-fmt-trim2", "trim2", "trim"], ["wb-fmt-trim3", "trim3", "trim"],
      ["wb-fmt-ibcolor", "ibcolor", "imageborder"], ["wb-fmt-ibwidth", "ibwidth", "imageborder"],
      ["wb-fmt-r0", "r0", "radii"], ["wb-fmt-r1", "r1", "radii"], ["wb-fmt-r2", "r2", "radii"], ["wb-fmt-r3", "r3", "radii"],
      ["wb-fmt-ink", "ink", "text"], ["wb-fmt-lh", "lh", "text"], ["wb-fmt-ls", "ls", "text"], ["wb-fmt-dir", "dir", "text"],
    ]) {
      if (!takes.has(row)) continue;
      const el = document.getElementById(id);
      if (!el || document.activeElement === el) continue;
      wbFmtShowMixed(el, mixed(field), wbFmtValue(first, field));
    }
    if (takes.has("fill")) {
      const fillField = document.getElementById("wb-fmt-fill");
      const fillOn = document.getElementById("wb-fmt-fill-on");
      if (fillOn && document.activeElement !== fillOn) {
        fillOn.checked = wbFmtValue(first, "fill-on");
        fillOn.indeterminate = mixed("fill-on");
      }
      if (fillField) fillField.classList.toggle("wb-colour-off", !mixed("fill-on") && !wbFmtValue(first, "fill-on"));
    }
    // The second colour is dimmed while there is no gradient for it to belong to.
    document.getElementById("wb-fmt-gradient")?.classList.toggle("wb-colour-off", !mixed("gradient-dir") && wbFmtValue(first, "gradient-dir") === "none");
    for (const [id, field] of [["wb-fmt-shadow", "shadow"], ["wb-fmt-rough", "rough"], ["wb-fmt-flow", "flow"], ["wb-fmt-textpath", "textpath"], ["wb-fmt-fit", "fit"]]) {
      const box = document.getElementById(id);
      if (!takes.has(field) || !box || document.activeElement === box) continue;
      box.checked = wbFmtValue(first, field);
      box.indeterminate = mixed(field);
    }
    const sticky = entries.find((e) => e.kind === "object" && wbIsSticky(e.item));
    if (sticky) set("wb-fmt-fold", wbStickyFolds(sticky.item), "checked");
    const lane = entries.find((e) => e.kind === "object" && e.item.kind === "frame");
    if (lane) set("wb-fmt-stack", Boolean(lane.item.data?.stack), "checked");
    const table = entries.find((e) => e.kind === "object" && e.item.kind === "table");
    if (table) {
      set("wb-fmt-tableheader", Boolean(table.item.data?.header), "checked");
      set("wb-fmt-stripes", Boolean(table.item.data?.stripes), "checked");
    }
    if (takes.has("pixels")) {
      for (const [id, field] of [["wb-fmt-flipx", "flipx"], ["wb-fmt-flipy", "flipy"], ["wb-fmt-grey", "grey"]]) {
        document.getElementById(id)?.setAttribute("aria-pressed", mixed(field) ? "mixed" : String(wbFmtValue(first, field)));
      }
    }
    for (const [name, field] of Object.entries(WB_FMT_SLIDERS)) if (takes.has(field)) wbFmtShowSlider(name, mixed(name), wbFmtValue(first, name));
    if (takes.has("linklook")) {
      for (const [id, field] of [["wb-fmt-lbold", "lbold"], ["wb-fmt-lchip", "lchip"]]) {
        document.getElementById(id)?.setAttribute("aria-pressed", mixed(field) ? "mixed" : String(wbFmtValue(first, field)));
      }
    }
    wbFmtState.label?.sync(takes, sharing);
    wbFmtState.effects?.sync(takes, sharing);
    if (takes.has("text")) {
      const pressed = (field, value) => {
        const some = sharing.map((e) => wbFmtValue(e, field) === value);
        return some.every(Boolean) ? "true" : some.some(Boolean) ? "mixed" : "false";
      };
      for (const button of panel.querySelectorAll("#wb-fmt-align [data-align]")) button.setAttribute("aria-pressed", pressed("align", button.dataset.align));
      for (const button of panel.querySelectorAll("#wb-fmt-valign [data-valign]")) button.setAttribute("aria-pressed", pressed("valign", button.dataset.valign));
      document.getElementById("wb-fmt-bold")?.setAttribute("aria-pressed", pressed("bold", true));
      document.getElementById("wb-fmt-italic")?.setAttribute("aria-pressed", pressed("italic", true));
      document.getElementById("wb-fmt-underline")?.setAttribute("aria-pressed", pressed("underline", true));
      document.getElementById("wb-fmt-strike")?.setAttribute("aria-pressed", pressed("strike", true));
      const fontField = document.getElementById("wb-fmt-font");
      if (fontField && document.activeElement !== fontField) wbFmtShowMixed(fontField, mixed("font"), wbFmtValue(first, "font"));
    }
    const box = wbFmtBox(entries);
    if (!box) return;
    set("wb-fmt-x", wbFmtState.opts?.show(box.minX) ?? Math.round(box.minX));
    set("wb-fmt-y", wbFmtState.opts?.show(box.minY) ?? Math.round(box.minY));
    set("wb-fmt-w", wbFmtState.opts?.show(box.maxX - box.minX) ?? Math.round(box.maxX - box.minX));
    set("wb-fmt-h", wbFmtState.opts?.show(box.maxY - box.minY) ?? Math.round(box.maxY - box.minY));
    set("wb-fmt-angle", Math.round(first.item.rotation || 0));
    wbFmtShowLink();
  }

  //: **The numbers follow the hand** (B29: "resizing or moving objects doesn't
  //: update their xywh values in the format panel in real time"). The panel was
  //: read on selection and after a save, so x/y/w/h held the start of a drag
  //: until it was released. A held pointer over the board now re-reads just
  //: those four fields, once a frame, and only while the Arrange tab shows them.
  function wbFormatLiveSoon(event) {
    if (wbFmtState.fmtLiveQueued || !(event.buttons & 1) || !wbFormatIsOpen() || wbFmtState.fmtShown !== "arrange") return;
    wbFmtState.fmtLiveQueued = true;
    wbFmtFrameSoon();
  }

  function wbFormatLiveRead() {
    const box = wbFmtBox(wbFmtEntries());
    if (!box) return;
    const set = (id, value) => {
      const el = document.getElementById(id);
      if (el && document.activeElement !== el) el.value = value;
    };
    set("wb-fmt-x", wbFmtState.opts?.show(box.minX) ?? Math.round(box.minX));
    set("wb-fmt-y", wbFmtState.opts?.show(box.minY) ?? Math.round(box.minY));
    set("wb-fmt-w", wbFmtState.opts?.show(box.maxX - box.minX) ?? Math.round(box.maxX - box.minX));
    set("wb-fmt-h", wbFmtState.opts?.show(box.maxY - box.minY) ?? Math.round(box.maxY - box.minY));
  }

  //: --- Edit data (draw.io's custom properties; canvasdepth2) ----------------
  //:
  //: `data.props {name: value}` on one selected item, as rows of two fields
  //: and a remove button. A change is read off every row at once and written
  //: as one Undo step; a row with no name is not kept.
  const WB_PROP_NAME = /^[A-Za-z][\w .-]{0,39}$/;

  function wbFmtPropRow(name = "", value = "") {
    const li = document.createElement("li");
    li.className = "wb-fmt-prop";
    const key = document.createElement("input");
    key.className = "wb-fmt-prop-name";
    key.value = name;
    key.maxLength = 40;
    key.placeholder = "Name";
    key.setAttribute("aria-label", "Property name");
    const val = document.createElement("input");
    val.className = "wb-fmt-prop-value";
    val.value = value;
    val.maxLength = 200;
    val.placeholder = "Value";
    val.setAttribute("aria-label", name ? `Value of ${name}` : "Property value");
    const remove = smallButton("ph:x", name ? `Remove ${name}` : "Remove this property", () => {
      li.remove();
      wbFmtSaveProps();
    });
    remove.classList.add("wb-fmt-prop-remove");
    li.append(key, val, remove);
    return li;
  }

  function wbFmtSyncProps(entries) {
    const list = document.getElementById("wb-fmt-props");
    if (!list || list.contains(document.activeElement)) return;
    const add = document.getElementById("wb-fmt-prop-add");
    const one = entries.length === 1 && WB_FMT_FIELDS[wbFmtKind(entries[0])]?.includes("props") ? entries[0] : null;
    if (add) add.hidden = !one;
    list.dataset.item = one ? `${one.kind}:${one.id}` : "";
    //: The item's own properties: a sketch's data, an object's data, or none.
    const props = one ? ((one.kind === "sketch" ? wbFmtSketch(one) : one.item.data || {}).props) : null;
    list.replaceChildren(...(one ? Object.entries(props && typeof props === "object" ? props : {}).map(([k, v]) => wbFmtPropRow(k, String(v))) : []));
    if (!one && entries.length > 1) {
      const li = document.createElement("li");
      li.className = "muted wb-lib-note";
      li.textContent = "Select one item to see and change its data.";
      list.append(li);
    }
  }

  //: One save at a time, each reading the rows when it runs: a name and then
  //: its value typed straight on are two changes, and two PUTs in flight can
  //: land in either order.
  function wbFmtSaveProps() {
    wbFmtState.propsChain = (wbFmtState.propsChain || Promise.resolve()).then(wbFmtWriteProps, wbFmtWriteProps);
    return wbFmtState.propsChain;
  }

  function wbFmtWriteProps() {
    const list = document.getElementById("wb-fmt-props");
    if (!list) return;
    const props = {};
    let refused = "";
    for (const row of list.querySelectorAll(".wb-fmt-prop")) {
      const name = row.querySelector(".wb-fmt-prop-name").value.trim();
      if (!name) continue;
      if (!WB_PROP_NAME.test(name)) {
        refused = name;
        continue;
      }
      props[name] = row.querySelector(".wb-fmt-prop-value").value.slice(0, 200);
    }
    if (refused) toast(`"${refused}" cannot be a name: start with a letter, then letters, digits, spaces, dots, dashes or underscores.`, "info");
    const keys = Object.keys(props).slice(0, 30);
    const value = keys.length ? Object.fromEntries(keys.map((k) => [k, props[k]])) : undefined;
    return wbFmtApply("props", () => ({ props: value }), "Data saved.");
  }

  //: The arrange buttons, from the command table: icon-only, named by the
  //: table's label and key, greyed (`aria-disabled`) by `wbSyncCommandRows`
  //: when they do not apply.
  function wbFormatCommandButtons() {
    const host = document.getElementById("wb-format-commands");
    if (!host || host.childElementCount) return;
    const groups = [
      ["Order", ["order-front", "order-forward", "order-backward", "order-back"]],
      //: Three a row, so every run fits the field column beside its name
      //: (INBOX 1510(a), one grid): six in one run wrapped under the label.
      ["Align across", ["align-left", "align-hcenter", "align-right"]],
      ["Align down", ["align-top", "align-vcenter", "align-bottom"]],
      ["Space and size", ["distribute-h", "distribute-v", "same-width", "same-height"]],
      ["Group and lock", ["group", "ungroup", "lock"]],
    ];
    for (const [name, ids] of groups) {
      const row = document.createElement("div");
      row.className = "wb-fmt-row";
      const label = document.createElement("span");
      label.className = "wb-fmt-label";
      label.textContent = name;
      const buttons = document.createElement("span");
      buttons.className = "wb-fmt-buttons";
      buttons.setAttribute("role", "group");
      buttons.setAttribute("aria-label", name);
      for (const id of ids) {
        const command = WB_COMMAND_BY_ID.get(id);
        if (!command) continue;
        const button = document.createElement("button");
        button.type = "button";
        button.className = "ghost small icon-only";
        button.dataset.wbCmd = id;
        const words = command.keys ? `${command.label} (${command.keys})` : command.label;
        button.title = words;
        button.setAttribute("aria-label", command.label);
        if (command.keys) button.setAttribute("aria-keyshortcuts", command.keys.replace(/Ctrl/g, "Control"));
        const icon = document.createElement("i");
        icon.className = `ph ph-${command.icon.replace(/^ph:/, "")}`;
        icon.setAttribute("aria-hidden", "true");
        button.append(icon);
        buttons.append(button);
      }
      row.append(label, buttons);
      host.append(row);
    }
  }

  //: The fields a change of either end (its mark or its size) writes.
  function wbFmtCapFields(kind, parsed, caps) {
    if (kind === "arrow") {
      const d = wbRegenerateShapeCaps(parsed.d, caps.startCap, caps.endCap, (parsed.width || 3) * 4 + 6, caps);
      return { d, startCap: caps.startCap, endCap: caps.endCap, ...wbCapSizeFields(caps) };
    }
    return { startCap: caps.startCap, endCap: caps.endCap, endStyle: undefined, ...wbCapSizeFields(caps) };
  }

  //: Escape closes the Format panel; so does its own shortcut (Ctrl or Cmd, Shift, P), which the page must not also act on.
  function wbFmtPanelKeydown(e) {
    if (e.key === "Escape" && !e.defaultPrevented) {
      e.preventDefault();
      wbFormatClose();
    } else if ((e.ctrlKey || e.metaKey) && e.shiftKey && !e.altKey && e.key.toLowerCase() === "p") {
      e.preventDefault();
      e.stopPropagation();
      wbFormatClose();
    }
  }

  onSurface("board", () => {
    const panel = wbFormatPanel();
    if (!panel) return;
    wbFormatCommandButtons();
    for (const host of panel.querySelectorAll("span[data-alpha-for]")) wbFmtPresetMenu(host);
    //: Capture phase: a drag's own handlers stop the event, and the read waits
    //: for the next frame, after they have moved the item.
    SURFACES.on("board", document, "pointermove", wbFormatLiveSoon, true);
    //: The panel's two end lists are the bar's, groups and drawn examples
    //: included (the row label says which end).
    for (const which of ["start", "end"]) {
      const from = document.getElementById(`wb-prop-${which}cap`);
      const to = document.getElementById(`wb-fmt-${which}cap`);
      if (!from || !to || to.options.length) continue;
      for (const node of from.children) to.append(node.cloneNode(true));
    }
    const on = (id, type, fn) => document.getElementById(id)?.addEventListener(type, fn);
    on("wb-format-close", "click", () => wbFormatClose());
    on("wb-format-btn", "click", () => wbFormatToggle());
    panel.addEventListener("click", (e) => {
      const tab = e.target.closest("[data-format-tab]");
      if (tab) {
        wbFmtState.fmtTab = tab.dataset.formatTab;
        wbFormatSync();
        return;
      }
      const cmd = e.target.closest("[data-wb-cmd]");
      //: A greyed button still runs, so the table's toast says why it did not.
      if (cmd && panel.contains(cmd)) Promise.resolve(wbRunCommand(cmd.dataset.wbCmd)).then(() => wbFormatSyncSoon());
    });
    //: The tabs are one Tab stop; Left and Right (and Home, End) walk them.
    panel.querySelector(".wb-format-tabs")?.addEventListener("keydown", (e) => {
      const tabs = [...panel.querySelectorAll("[data-format-tab]:not([hidden])")];
      const i = tabs.findIndex((tab) => tab.dataset.formatTab === wbFmtState.fmtShown);
      const next = { ArrowRight: i + 1, ArrowLeft: i - 1, Home: 0, End: tabs.length - 1 }[e.key];
      if (next === undefined) return;
      e.preventDefault();
      const to = tabs[(next + tabs.length) % tabs.length];
      wbFmtState.fmtTab = to.dataset.formatTab;
      wbFormatSync();
      to.focus();
    });
    panel.addEventListener("keydown", wbFmtPanelKeydown);

    on("wb-fmt-stroke", "change", (e) => wbFmtApply("stroke", (entry) => (entry.kind === "sketch" ? { color: e.target.value } : { border_color: e.target.value }), "Line colour changed."));
    on("wb-fmt-width", "change", (e) => {
      const width = Math.max(1, Math.min(40, Number(e.target.value) || 3));
      //: A smoothed stroke is an outline, so its new width is drawn again from its points (L-whiteboard-31).
      wbFmtApply("width", (entry) => ({ width, ...(entry.kind === "sketch" ? wbFmtState.inkMore?.rebuild(wbSketchParsedData(entry.item), width, wbPathBBox) : {}) }), `Line width ${width}.`);
    });
    on("wb-fmt-pattern", "change", (e) => {
      const typed = e.target.value.trim();
      const numbers = typed ? wbDashPatternOf(typed) : null;
      if (typed && !numbers) {
        toast("Dashes are numbers like 8 4, up to six, each at most 200.");
        //: The sync leaves a focused field alone, so put the saved pattern back here.
        const first = wbFmtEntries().find((entry) => wbFmtKind(entry));
        e.target.value = first ? wbFmtValue(first, "pattern") : "";
        return;
      }
      wbFmtApply("pattern", () => ({ dashPattern: numbers ? numbers.join(" ") : undefined }), numbers ? "Custom dashes set." : "Custom dashes cleared.");
    });
    on("wb-fmt-alt", "change", (e) => { const alt = e.target.value.replace(/\s+/g, " ").trim().slice(0, 200); wbFmtApply("alt", () => ({ alt: alt || undefined }), alt ? "Alt text set." : "Alt text removed."); }); //: Alt text, L-whiteboard-181
    on("wb-fmt-crop", "change", (e) => {
      const crop = e.target.value;
      wbFmtApply("crop", () => ({ crop: crop || undefined }), crop ? `Picture cropped to ${e.target.selectedOptions[0].textContent.toLowerCase()}.` : "Picture crop taken off.");
    });
    //: Save to Library and Show captions (owner-1026b K18). A picture on a board stays on the board: it is
    //: not in the Library, not searched, not read. Save to Library files it (and starts its readers); Show
    //: captions draws a saved picture's caption as one muted line under it, off until asked for.
    wbFmtState.saveImagesToLibrary = async () => {
      const urls = wbFmtEntries().filter((e) => e.kind === "object" && e.item.kind === "image").map((e) => e.item.data?.url).filter(Boolean);
      let saved = 0;
      try {
        for (const url of urls) {
          const meta = await apiJson(`/media/meta/${encodeURIComponent(url.split("/").pop())}`, { headers: authHeaders() });
          if (!meta.board_only) continue;
          await apiJson(`/media/${meta.id}/library`, { method: "POST", headers: authHeaders() });
          wbFmtState.captions?.delete(url);
          saved += 1;
        }
      } catch (err) {
        return toast(err?.message || "The picture could not be saved to the Library.", true, { action: ["Try again", () => wbFmtState.saveImagesToLibrary()] });
      }
      toast(saved ? "Saved to the Library. Its caption is written in the background." : "That picture is already in the Library.");
    };
    on("wb-fmt-tolibrary", "click", () => wbFmtState.saveImagesToLibrary());
    on("wb-fmt-showcaption", "change", (e) => {
      prefs.set("wb-show-captions", e.target.checked ? "1" : "0");
      wbFmtState.captions = new Map();
      wbFmtState.paintCaptions();
      //: The same pref draws under a note's pictures in a card and a graph popup.
      if (typeof imageLayout === "function") imageLayout.paintCaptions();
    });
    if (document.getElementById("wb-fmt-showcaption")) document.getElementById("wb-fmt-showcaption").checked = prefs.get("wb-show-captions", null) === "1";
    //: Replace picture: the button opens the file box; the new file is uploaded and the picture's address
    //: swapped in one Undo step, so its place, size, crop and style stay.
    on("wb-fmt-replace", "click", () => document.getElementById("wb-fmt-replace-file")?.click());
    on("wb-fmt-replace-file", "change", async (e) => {
      const file = e.target.files?.[0];
      e.target.value = "";
      if (!file || !file.type?.startsWith("image/")) return;
      if (file.size > 50 * 1024 * 1024) return toast("That picture is over 50 MB. Pick a smaller one.");
      try {
        const url = await wbInstances.outbox.upload(file); // offline: kept on this tab, sent with the save (L-whiteboard-118)
        await wbFmtApply("replace", () => ({ url }), "Picture replaced.");
      } catch (err) {
        toast(err?.message || "The picture could not be uploaded.");
      }
    });
    //: Edit image: a quarter turn, two flips, greyscale and two sliders, all kept as the picture's style
    //: (the file is untouched), each one Undo step; Reset clears them together.
    const PIX_KEYS = ["turn", "flip_x", "flip_y", "grey", "bright", "contrast"];
    on("wb-fmt-turn", "click", () => wbFmtApply("pixels", (entry) => ({ turn: ((Number(wbFmtValue(entry, "turn")) + 90) % 360) || undefined }), "Picture turned a quarter."));
    on("wb-fmt-flipx", "click", () => wbFmtApply("pixels", (entry) => ({ flip_x: wbFmtValue(entry, "flipx") ? undefined : true }), "Picture flipped left to right."));
    on("wb-fmt-flipy", "click", () => wbFmtApply("pixels", (entry) => ({ flip_y: wbFmtValue(entry, "flipy") ? undefined : true }), "Picture flipped top to bottom."));
    on("wb-fmt-grey", "click", () => wbFmtApply("pixels", (entry) => ({ grey: wbFmtValue(entry, "grey") ? undefined : true }), "Greyscale toggled."));
    for (const [id, key, word] of [["wb-fmt-bright", "bright", "Brightness"], ["wb-fmt-contrast", "contrast", "Contrast"]]) {
      on(id, "change", (e) => {
        const pct = boxNumber(e.target, 20, 200);
        wbFmtApply("pixels", () => ({ [key]: pct === undefined || pct === 100 ? undefined : pct }), pct === undefined ? `${word} as shot.` : `${word} ${pct}.`);
      });
    }
    on("wb-fmt-pixreset", "click", () => wbFmtApply("pixels", () => Object.fromEntries(PIX_KEYS.map((k) => [k, undefined])), "Picture edits cleared."));
    //: **Crop on the picture**: a box with eight handles over the picture, in the picture's own (turned)
    //: frame; dragging a handle moves that edge and writes the same `trim` the four numbers write, so
    //: the numbers stay as the exact path. The box keeps its place: only the edges you drag move.
    //: Arrow keys on a focused handle nudge it a percent. Escape or the button again ends it.
    const cropBox = { frame: null };
    const cropKey = (e) => {
      if (e.key === "Escape" && cropBox.frame) {
        e.preventDefault();
        e.stopPropagation();
        cropClose();
      }
    };
    const cropClose = () => {
      const cropHost = cropBox.frame?.parentNode; cropBox.frame?.remove(); cropBox.frame = null; if (cropHost) wbArmHandles.mirror(cropHost);
      wbFmtState.cropEdit = null;
      document.getElementById("wb-fmt-cropbox")?.setAttribute("aria-pressed", "false");
      document.removeEventListener("keydown", cropKey, true);
    };
    const cropOpen = () => {
      const entry = wbFmtEntries().find((e) => e.kind === "object" && e.item.kind === "image");
      const el = entry && wbInstances.query(`#wb-html-layer .wb-object[data-id="${entry.id}"]`);
      if (!el) return;
      const frame = document.createElement("div");
      frame.className = "wb-crop-frame";
      const rect = document.createElement("div");
      rect.className = "wb-crop-rect";
      frame.append(rect);
      for (const name of ["nw", "n", "ne", "e", "se", "s", "sw", "w"]) {
        const grip = document.createElement("button");
        grip.type = "button";
        grip.className = "wb-crop-grip";
        grip.dataset.grip = name;
        grip.setAttribute("aria-label", `Crop handle ${name.toUpperCase()}`);
        rect.append(grip);
      }
      el.append(frame); wbArmHandles.mirror(el);
      cropBox.frame = frame;
      wbFmtState.cropEdit = { id: entry.id, close: cropClose };
      document.getElementById("wb-fmt-cropbox")?.setAttribute("aria-pressed", "true");
      document.addEventListener("keydown", cropKey, true);
      let trim = [0, 1, 2, 3].map((i) => Number(entry.item.data?.trim?.[i]) || 0);
      const place = () => {
        const pix = wbPixel(entry.item.data, el.offsetWidth, el.offsetHeight);
        frame.style.width = `${pix.w}px`;
        frame.style.height = `${pix.h}px`;
        frame.style.transform = `translate(-50%, -50%) ${pix.transform.replace("translate(-50%, -50%)", "").trim()}`.trim();
        rect.style.inset = `${trim[0]}% ${trim[1]}% ${trim[2]}% ${trim[3]}%`;
        const img = el.querySelector("img");
        if (img) img.style.clipPath = wbCropClip(entry.item.data?.crop, trim.some(Boolean) ? trim : undefined) || "";
      };
      place();
      const fits = (t) => t[0] + t[2] < 95 && t[1] + t[3] < 95;
      const commit = () => {
        const whole = trim.map((v) => Math.round(v));
        const set = whole.some(Boolean) && fits(whole);
        trim = set ? whole : [0, 0, 0, 0];
        wbFmtApply("trim", () => ({ trim: set ? whole : undefined }), set ? "Picture trimmed." : "Picture trim taken off.");
        place();
      };
      const move = (name, from, dx, dy) => {
        const next = from.slice();
        const w = frame.offsetWidth || 1, h = frame.offsetHeight || 1;
        if (name.includes("n")) next[0] = from[0] + (dy / h) * 100;
        if (name.includes("s")) next[2] = from[2] - (dy / h) * 100;
        if (name.includes("w")) next[3] = from[3] + (dx / w) * 100;
        if (name.includes("e")) next[1] = from[1] - (dx / w) * 100;
        const clamped = next.map((v) => Math.max(0, Math.min(90, v)));
        return fits(clamped) ? clamped : from;
      };
      for (const grip of frame.querySelectorAll(".wb-crop-grip")) {
        grip.addEventListener("pointerdown", (e) => {
          e.stopPropagation();
          e.preventDefault();
          grip.setPointerCapture(e.pointerId);
          const from = trim.slice();
          //: Screen pixels to the picture's own frame: the frame's turn and flips are an orthogonal matrix, so
          //: its inverse is its transpose, and the board's zoom is the box's drawn size over its layout size.
          const m = new DOMMatrix(getComputedStyle(frame).transform);
          const drawn = frame.getBoundingClientRect();
          const turned = Math.abs(m.b) > 0.5;
          const scale = (turned ? drawn.width / (frame.offsetHeight || 1) : drawn.width / (frame.offsetWidth || 1)) || 1;
          const at = [e.clientX, e.clientY];
          const drag = (ev) => {
            const sx = (ev.clientX - at[0]) / scale, sy = (ev.clientY - at[1]) / scale;
            trim = move(grip.dataset.grip, from, m.a * sx + m.b * sy, m.c * sx + m.d * sy);
            place();
          };
          const stop = () => {
            grip.removeEventListener("pointermove", drag);
            grip.removeEventListener("pointerup", stop);
            grip.removeEventListener("pointercancel", stop);
            commit();
          };
          grip.addEventListener("pointermove", drag);
          grip.addEventListener("pointerup", stop);
          grip.addEventListener("pointercancel", stop);
        });
        grip.addEventListener("keydown", (e) => {
          const step = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[e.key];
          if (!step) return;
          e.preventDefault();
          e.stopPropagation();
          trim = move(grip.dataset.grip, trim, (step[0] * frame.offsetWidth) / 100, (step[1] * frame.offsetHeight) / 100);
          commit();
        });
      }
    };
    on("wb-fmt-cropbox", "click", () => (cropBox.frame ? cropClose() : cropOpen()));
    //: A rectangle crop: percent cut from the top, right, bottom and left; all empty is no trim.
    for (const edge of [0, 1, 2, 3]) {
      on(`wb-fmt-trim${edge}`, "change", () => {
        const trim = [0, 1, 2, 3].map((i) => boxNumber(document.getElementById(`wb-fmt-trim${i}`), 0, 90) || 0);
        const set = trim.some(Boolean) && trim[0] + trim[2] < 95 && trim[1] + trim[3] < 95;
        wbFmtApply("trim", () => ({ trim: set ? trim : undefined }), set ? "Picture trimmed." : "Picture trim taken off.");
      });
    }
    on("wb-fmt-raw-apply", "click", () => wbFmtState.raw.apply());
    on("wb-fmt-linestyle", "change", (e) => {
      const style = e.target.value;
      //: Rounded keeps the radius an item already has, else 12.
      wbFmtApply("linestyle", (entry) => ({ round: style === "rounded" ? Number(wbFmtValue(entry, "round")) || 12 : undefined, curve: style === "curved" ? true : undefined }), `Line style: ${style}.`);
    });
    on("wb-fmt-round", "change", (e) => {
      const radius = Math.max(0, Math.min(80, Math.round(Number(e.target.value) || 0)));
      wbFmtApply("round", () => ({ round: radius || undefined }), radius ? `Corners rounded by ${radius}.` : "Corners sharp.");
    });
    //: A blank box is the default and clears the value; a number is clamped to the
    //: server's bound. Setting a shadow's shape turns the shadow on, since an
    //: offset on an item with no shadow shows nothing.
    const boxNumber = (el, min, max) => (el.value === "" ? undefined : Math.max(min, Math.min(max, Math.round(Number(el.value) || 0))));
    for (const [id, key, min, max, word] of [["wb-fmt-shx", "shadow_x", -60, 60, "across"], ["wb-fmt-shy", "shadow_y", -60, 60, "down"], ["wb-fmt-shb", "shadow_blur", 0, 60, "blur"]]) {
      on(id, "change", (e) => {
        const value = boxNumber(e.target, min, max);
        wbFmtApply("shadowset", () => ({ [key]: value, shadow: true }), value === undefined ? `Shadow ${word} default.` : `Shadow ${word} ${value}.`);
      });
    }
    on("wb-fmt-pad", "change", (e) => {
      const value = boxNumber(e.target, 0, 80);
      wbFmtApply("pad", () => ({ pad: value }), value === undefined ? "Padding default." : `Padding ${value}px.`);
    });
    //: A picture's border: the width turns it on (the colour defaults to a dark grey), a blank width takes it off.
    on("wb-fmt-ibwidth", "change", (e) => {
      const value = boxNumber(e.target, 0, 40);
      const colour = document.getElementById("wb-fmt-ibcolor")?.value || "#333333";
      wbFmtApply("imageborder", (entry) => ({ border_width: value || undefined, ...(value && !entry.item.data?.border_color ? { border_color: colour } : {}) }), value ? `Border ${value}px.` : "Border taken off.");
    });
    on("wb-fmt-ibcolor", "change", (e) => wbFmtApply("imageborder", () => ({ border_color: e.target.value }), "Border colour changed."));
    for (const corner of [0, 1, 2, 3]) {
      on(`wb-fmt-r${corner}`, "change", () => {
        const radii = [0, 1, 2, 3].map((i) => boxNumber(document.getElementById(`wb-fmt-r${i}`), 0, 200));
        const set = radii.some((r) => r !== undefined);
        wbFmtApply("radii", () => ({ radii: set ? radii.map((r) => r ?? 0) : undefined }), set ? "Corner radii set." : "Corner radii default.");
      });
    }
    on("wb-fmt-flow", "change",(e) => wbFmtApply("flow", () => ({ flow: e.target.checked || undefined }), e.target.checked ? "Flow on." : "Flow off."));
    on("wb-fmt-dash", "change", (e) => wbFmtApply("dash", () => ({ dash: e.target.value === "solid" ? undefined : e.target.value }), `Line ${e.target.value}.`));
    on("wb-fmt-fill-on", "change", (e) => {
      const colour = document.getElementById("wb-fmt-fill")?.value || "#3355ff";
      wbFmtApply("fill", (entry) => kit.wbColour.fillToggle(entry.kind === "sketch" ? "sketch" : entry.item.kind === "diagram" ? "diagram" : "object",
        entry.kind === "sketch" ? wbFmtSketch(entry) : entry.item.data, e.target.checked, colour), e.target.checked ? "Filled." : "Fill taken off.");
    });
    //: A gradient or a fill style needs a colour to start from, so choosing one
    //: on an unfilled shape fills it first. The two are alternatives: one choice
    //: clears the other.
    const fillBase = (entry) => {
      const s = wbFmtSketch(entry);
      return { fill: s.fill || document.getElementById("wb-fmt-fill")?.value || "#3355ff", fillOpacity: s.fillOpacity ?? 1 };
    };
    on("wb-fmt-fillstyle", "change", (e) => {
      const style = WB_FILL_STYLES.includes(e.target.value) ? e.target.value : "solid";
      wbFmtApply("fillstyle", (entry) => (entry.kind === "sketch"
        ? (style === "solid" ? { fillStyle: undefined } : { ...fillBase(entry), fillStyle: style, gradient: undefined })
        : null), style === "solid" ? "Plain fill." : `Fill style: ${e.target.selectedOptions[0]?.textContent || style}.`);
    });
    on("wb-fmt-gradient-dir", "change", (e) => {
      const dir = e.target.value;
      const to = wbHexColour(document.getElementById("wb-fmt-gradient")?.value) || "#ffffff";
      wbFmtApply("gradient", (entry) => (entry.kind === "sketch"
        ? (dir === "none" ? { gradient: undefined } : { ...fillBase(entry), gradient: { to, dir }, fillStyle: undefined })
        : null), dir === "none" ? "Gradient off." : `Gradient: ${e.target.selectedOptions[0]?.textContent || dir}.`);
    });
    on("wb-fmt-gradient", "change", (e) => {
      const to = wbHexColour(e.target.value) || "#ffffff";
      wbFmtApply("gradient", (entry) => {
        if (entry.kind !== "sketch") return null;
        const dir = wbFmtValue(entry, "gradient-dir");
        return { ...fillBase(entry), gradient: { to, dir: dir === "none" ? "s" : dir }, fillStyle: undefined };
      }, "Gradient colour changed.");
    });
    on("wb-fmt-fill", "change", (e) => wbFmtApply("fill", (entry) => kit.wbColour.fillColour(entry.kind === "sketch" ? "sketch" : entry.item.kind === "diagram" ? "diagram" : "object",
      entry.kind === "sketch" ? wbFmtSketch(entry) : entry.item.data, e.target.value), "Fill colour changed."));
    on("wb-fmt-alpha", "change", (e) => {
      const pct = Math.max(10, Math.min(100, Number(e.target.value) || 100));
      wbFmtApply("alpha", () => ({ alpha: pct >= 100 ? undefined : pct / 100 }), `Opacity ${pct}%.`);
    });
    //: A fill's opacity on a shape with no fill yet fills it first, so the
    //: slider and the presets always do what they say. 0 is a real answer.
    for (const name of Object.keys(WB_FMT_SLIDERS)) {
      on(`wb-fmt-${name}`, "input", (e) => {
        const out = document.getElementById(`wb-fmt-${name}-out`);
        if (out) out.textContent = `${e.target.value}%`;
      });
    }
    const alphaPct = (value) => Math.max(0, Math.min(100, Number.isFinite(Number(value)) && value !== "" ? Number(value) : 100));
    for (const name of ["fillalpha", "strokealpha", "inkalpha"]) on(`wb-fmt-${name}`, "change", (e) => kit.wbColour.setAlpha(name, alphaPct(e.target.value)));
    on("wb-fmt-fold", "change", (e) => wbFmtApply("fold", (entry) => (entry.kind === "object" && wbIsSticky(entry.item) ? { fold: e.target.checked } : null), e.target.checked ? "Corner folded." : "Corner flat."));
    on("wb-fmt-tableheader", "change", (e) => wbFmtApply("tableheader", (entry) => (entry.item.kind === "table" ? { header: e.target.checked || undefined } : null), e.target.checked ? "First row is a header." : "First row is plain."));
    //: A frame marked Stack keeps what it holds in a column; turning it on stacks at once, as one Undo step with the switch
    //: (wbFmtApply's gesture settles the lane before it closes, `wbRecordGesture`).
    on("wb-fmt-stack", "change", (e) => wbFmtApply("stack", (entry) => (entry.item.kind === "frame" ? { stack: e.target.checked || undefined } : null), e.target.checked ? "Frame stacks what it holds." : "Frame stacks nothing."));
    on("wb-fmt-stripes", "change", (e) => wbFmtApply("stripes", (entry) => (entry.item.kind === "table" ? { stripes: e.target.checked || undefined } : null), e.target.checked ? "Rows striped." : "Rows plain."));
    on("wb-fmt-shadow", "change", (e) => wbFmtApply("shadow", () => ({ shadow: e.target.checked || undefined }), e.target.checked ? "Shadow on." : "Shadow off."));
    //: An item that matches the board's look stores nothing, so it follows the
    //: board when the board's look changes.
    on("wb-fmt-rough", "change", (e) => {
      const board = wbBoardBackground().rough === true;
      wbFmtApply("rough", () => ({ rough: e.target.checked === board ? undefined : e.target.checked }), e.target.checked ? "Hand-drawn." : "Drawn plain.");
    });
    on("wb-fmt-route", "change", (e) => wbSetLinkRoute(e.target.value));
    on("wb-fmt-edgeshape", "change", (e) => {
      const shape = wbFmtState.shapeMore?.CONNECTOR_SHAPES.includes(e.target.value) ? e.target.value : "line";
      wbFmtApply("edgeshape", () => ({ shape: shape === "line" ? undefined : shape }), `Connector shape: ${wbFmtState.shapeMore.CONNECTOR_SHAPE_WORDS[shape]}.`);
    });
    //: The bends as numbers: one line of "x, y" pairs; empty clears them (the connector runs as its route would).
    on("wb-fmt-waypoints", "change", (e) => {
      const points = wbFmtState.shapeMore.parseWaypoints(e.target.value);
      if (!points) {
        toast("Bend points are pairs of numbers, like 120, 80; 200, 80.");
        wbFormatSyncSoon();
        return;
      }
      wbFmtApply("waypoints", () => ({ points: points.length ? points : undefined, bend: undefined }), points.length ? `${points.length === 1 ? "1 bend point" : `${points.length} bend points`} set.` : "Bends cleared.");
    });
    //: Arrow shape geometry (draw.io's `addArrowGeometry`): empty is the shape's own proportion, so it stores nothing.
    for (const [id, field, key, word, max] of [["wb-fmt-arrowbody", "arrowbody", "arrowBody", "Arrow body", 200], ["wb-fmt-arrowhead", "arrowhead", "arrowHead", "Arrow head", 400]]) {
      on(id, "change", (e) => {
        const size = e.target.value === "" ? null : Math.max(2, Math.min(max, Math.round(Number(e.target.value) || 0)));
        wbFmtApply(field, () => ({ [key]: size || undefined }), size ? `${word} ${size}.` : `${word} automatic.`);
      });
    }
    on("wb-fmt-textpath", "change", (e) => wbFmtApply("textpath", () => ({ label_path: e.target.checked || undefined }), e.target.checked ? "Label set along the line." : "Label flat again."));
    on("wb-fmt-jumps", "change", (e) => {
      const style = WB_JUMP_STYLES.includes(e.target.value) ? e.target.value : "none";
      wbFmtApply("jumps", () => ({ jumps: style === "none" ? undefined : style }), `Line jumps: ${e.target.selectedOptions[0]?.textContent || style}.`);
    });
    //: Empty is automatic, so it stores nothing.
    on("wb-fmt-jumpsize", "change", (e) => {
      const size = e.target.value === "" ? null : Math.max(2, Math.min(40, Math.round(Number(e.target.value) || 0)));
      wbFmtApply("jumpsize", () => ({ jumpSize: size || undefined }), size ? `Jump size ${size}.` : "Jump size automatic.");
    });
    on("wb-fmt-gapstart", "change", (e) => {
      const gap = Math.max(0, Math.min(60, Math.round(Number(e.target.value) || 0)));
      wbFmtApply("gapstart", () => ({ gapStart: gap || undefined }), gap ? `Start gap ${gap}.` : "Start touches the shape.");
    });
    on("wb-fmt-tip", "change", (e) => {
      const tip = e.target.value.trim().slice(0, 200);
      wbFmtApply("tip", () => ({ tip: tip || undefined }), tip ? "Tooltip set." : "Tooltip removed.");
    });
    on("wb-fmt-gapend", "change", (e) => {
      const gap = Math.max(0, Math.min(60, Math.round(Number(e.target.value) || 0)));
      wbFmtApply("gapend", () => ({ gapEnd: gap || undefined }), gap ? `End gap ${gap}.` : "End touches the shape.");
    });
    for (const which of ["start", "end"]) {
      on(`wb-fmt-${which}cap`, "change", (e) => wbFmtApply("caps", (entry, kind) => {
        const parsed = wbFmtSketch(entry);
        //: A drawn line carries its ends in its path, so the path is redrawn;
        //: a connector's are drawn from the two fields at render time.
        const caps = kind === "arrow" ? wbSketchCaps(parsed) : wbLinkCaps(parsed);
        caps[`${which}Cap`] = e.target.value;
        return wbFmtCapFields(kind, parsed, caps);
      }, `${which === "start" ? "Start" : "End"}: ${e.target.selectedOptions[0]?.textContent || e.target.value}.`));
      on(`wb-fmt-${which}size`, "change", (e) => wbFmtApply("caps", (entry, kind) => {
        const parsed = wbFmtSketch(entry);
        const caps = kind === "arrow" ? wbSketchCaps(parsed) : wbLinkCaps(parsed);
        caps[`${which}Size`] = e.target.value;
        return wbFmtCapFields(kind, parsed, caps);
      }, `${which === "start" ? "Start" : "End"} size: ${e.target.selectedOptions[0]?.textContent || e.target.value}.`));
    }
    on("wb-fmt-label-t", "change", (e) => {
      const pct = Math.max(5, Math.min(95, Number(e.target.value) || 50));
      wbFmtApply("label-t", () => ({ label_t: pct === 50 ? undefined : pct / 100 }), `Label at ${pct}% along the line.`);
    });
    //: A connector's label look (audit t20#12): size, colour, bold and a chip
    //: behind the words, saved beside `label_t` and painted by `wbPaintLinkLabel`.
    on("wb-fmt-lsize", "change", (e) => {
      const size = Math.max(8, Math.min(72, Math.round(Number(e.target.value) || 16)));
      wbFmtApply("linklook", () => ({ label_size: size === 16 ? undefined : size }), `Label size ${size}.`);
    });
    on("wb-fmt-lcolor", "change", (e) => wbFmtApply("linklook", () => ({ label_color: e.target.value }), "Label colour changed."));
    for (const [id, key, word] of [["wb-fmt-lbold", "label_bold", "Label bold"], ["wb-fmt-lchip", "label_chip", "Label chip"]]) {
      on(id, "click", (e) => {
        const next = e.currentTarget.getAttribute("aria-pressed") !== "true";
        e.currentTarget.setAttribute("aria-pressed", String(next));
        wbFmtApply("linklook", () => ({ [key]: next || undefined }), `${word} ${next ? "on" : "off"}.`);
      });
    }
    const textPatch = (shapeKey, objectKey, value) => (entry, kind) => (kind === "shape" ? { [shapeKey]: value } : { [objectKey]: value });
    on("wb-fmt-size", "change", (e) => {
      const size = Math.max(8, Math.min(200, Math.round(Number(e.target.value) || 16)));
      wbFmtApply("text", textPatch("label_size", "font_size", size), `Text size ${size}.`);
    });
    on("wb-fmt-ink", "change", (e) => wbFmtApply("text", textPatch("label_color", "color", e.target.value), "Text colour changed."));
    on("wb-fmt-font", "change", (e) => {
      const face = e.target.value && e.target.value !== "default" ? e.target.value : undefined;
      wbFmtApply("text", textPatch("label_font", "font_family", face), face ? `Font: ${e.target.selectedOptions[0]?.textContent}.` : "Font back to the default.");
    });
    for (const [id, shapeKey, objectKey, word] of [
      ["wb-fmt-bold", "label_bold", "bold", "Bold"], ["wb-fmt-italic", "label_italic", "italic", "Italic"],
      ["wb-fmt-underline", "label_underline", "underline", "Underline"], ["wb-fmt-strike", "label_strike", "strike", "Strikethrough"],
    ]) {
      on(id, "click", (e) => {
        const next = e.currentTarget.getAttribute("aria-pressed") !== "true";
        e.currentTarget.setAttribute("aria-pressed", String(next));
        wbFmtApply("text", textPatch(shapeKey, objectKey, next || undefined), `${word} ${next ? "on" : "off"}.`);
      });
    }
    on("wb-fmt-lh", "change", (e) => {
      const raw = Number(e.target.value);
      const lh = raw > 0 ? Math.max(0.8, Math.min(3, Math.round(raw * 20) / 20)) : undefined;
      wbFmtApply("text", textPatch("label_lh", "line_height", lh), lh ? `Line spacing ${lh}.` : "Line spacing automatic.");
    });
    on("wb-fmt-ls", "change", (e) => {
      const raw = Number(e.target.value);
      const ls = raw ? Math.max(-5, Math.min(30, Math.round(raw * 2) / 2)) : undefined;
      wbFmtApply("text", textPatch("label_ls", "letter_spacing", ls), ls ? `Letter spacing ${ls}px.` : "Letter spacing normal.");
    });
    //: Direction and text opacity (draw.io's Text tab, INBOX 1510(a)): the
    //: default is stored as no value, so a reset box and an untouched one match.
    on("wb-fmt-dir", "change", (e) => {
      const dir = e.target.value || undefined;
      wbFmtApply("text", textPatch("label_dir", "text_dir", dir), dir ? `Text ${e.target.selectedOptions[0]?.textContent.toLowerCase()}.` : "Text left to right.");
    });
    on("wb-fmt-fit", "change", () => wbToggleLabelFit());
    on("wb-fmt-align", "click", (e) => {
      const button = e.target.closest("[data-align]");
      if (!button) return;
      wbFmtApply("text", textPatch("label_align", "align", button.dataset.align), `Text aligned ${button.dataset.align}.`);
    });
    on("wb-fmt-valign", "click", (e) => {
      const button = e.target.closest("[data-valign]");
      if (!button) return;
      const at = button.dataset.valign;
      //: The kind's own default is stored as no value, so a reset style and a
      //: box never touched read the same.
      wbFmtApply("text", (entry, kind) => {
        const plain = kind === "shape" ? "middle" : "top";
        return kind === "shape" ? { label_valign: at === plain ? undefined : at } : { valign: at === plain ? undefined : at };
      }, `Text at the ${at}.`);
    });
    on("wb-fmt-link", "click", wbFmtToggleLink);
    for (const axis of ["x", "y", "w", "h"]) {
      on(`wb-fmt-${axis}`, "change", (e) => wbFmtGeometry(axis, wbFmtState.opts?.read(e.target.value) ?? Number(e.target.value)));
    }
    on("wb-fmt-angle", "change", (e) => wbFmtAngle(Number(e.target.value) || 0));
    on("wb-fmt-aspect", "change", (e) => wbFmtAspect(Number(e.target.value)));
    on("wb-fmt-flip-h", "click", () => wbFmtFlip("h"));
    on("wb-fmt-flip-v", "click", () => wbFmtFlip("v"));
    on("wb-fmt-save-style", "click", () => wbRunCommand("save-style"));
    on("wb-fmt-props", "change", () => wbFmtSaveProps());
    on("wb-fmt-prop-add", "click", () => {
      const row = wbFmtPropRow();
      document.getElementById("wb-fmt-props")?.append(row);
      row.querySelector("input")?.focus();
    });
    on("wb-fmt-copy-style", "click", () => document.getElementById("wb-copy-style")?.click());
    on("wb-fmt-paste-style", "click", () => document.getElementById("wb-paste-style")?.click());
  });

  //: --- Text commands (draw.io's "Clear formatting", and its font size steps) ---
  //:
  //: Both go through `wbFmtApply("text", ...)`, so a selection of a shape and a
  //: text box is one step on the stack and an item with no text of its own is
  //: skipped.
  const WB_TEXT_LOOK_KEYS = {
    shape: ["label_size", "label_color", "label_bold", "label_italic", "label_underline", "label_strike", "label_font", "label_align", "label_valign", "label_fit", "label_lh", "label_ls", "label_shadow", "label_dir", "label_alpha"],
    text: ["font_size", "color", "bold", "italic", "underline", "strike", "font_family", "align", "valign", "line_height", "letter_spacing", "text_shadow", "text_dir", "text_alpha"],
  };

  //: Shrink to fit, on or off for every selected shape as one step: on unless
  //: every one of them already shrinks.
  function wbToggleLabelFit() {
    const shapes = wbFmtEntries().filter((e) => wbFmtKind(e) === "shape");
    const next = !shapes.length || !shapes.every((e) => wbFmtValue(e, "fit"));
    return wbFmtApply("fit", () => ({ label_fit: next || undefined }), next ? "The text shrinks to fit the shape." : "The text keeps its size.");
  }

  function wbClearTextFormat() {
    return wbFmtApply("text", (entry, kind) => {
      const keys = WB_TEXT_LOOK_KEYS[kind];
      return keys ? Object.fromEntries(keys.map((key) => [key, undefined])) : null;
    }, "Text formatting cleared.");
  }

  function wbStepFontSize(delta) {
    return wbFmtApply("text", (entry, kind) => {
      const size = Math.max(8, Math.min(200, Math.round(Number(wbFmtValue(entry, "size")) + delta)));
      return kind === "shape" ? { label_size: size } : { font_size: size };
    }, delta > 0 ? "Text larger." : "Text smaller.");
  }

  //: --- draw.io's arrange and edit commands (whiteboard-1018) ---
  //:
  //: Each is one `wbRecordGesture`, so a selection of many is one undo step.

  //: Turn 90 degrees: a card, text box or picture takes 90 more on its
  //: `rotation`; a drawn shape has its turn baked into its path, so the path is
  //: turned about its own centre. Each item turns about its own centre, and a
  //: connector follows its ends.
  function wbTurnSelection(degrees = 90) {
    wbFmtState.keys?.record({ kind: "turn", deg: degrees });
    return wbRecordGesture(async () => {
      const entries = wbFmtEntries().filter((e) => !wbIsLocked(e.kind, e.item) && e.bbox);
      let turned = 0;
      const saves = [];
      for (const e of entries) {
        if (e.kind === "sketch") {
          const parsed = wbSketchParsedData(e.item);
          if (typeof parsed?.d !== "string") continue;
          wbSketchSetD(e.item, wbTransformPathD(parsed.d, {
            rotate: degrees, anchorX: (e.bbox.minX + e.bbox.maxX) / 2, anchorY: (e.bbox.minY + e.bbox.maxY) / 2,
          }), (t) => t + degrees);
          saves.push({ kind: "sketch", item: e.item });
        } else {
          if (wbFmtKind(e) === "topic") continue;
          e.item.rotation = ((Math.round((e.item.rotation || 0) + degrees) % 360) + 360) % 360 || null;
          saves.push({ kind: e.kind, item: e.item });
        }
        turned += 1;
      }
      await wbSaveMany(saves);
      if (turned) wbAnnounce(`Turned ${degrees} degrees.`);
      else toast("Select a shape, note or picture to turn it.");
    }).then(() => wbScheduleRender());
  }

  //: Remove from group: the selected members leave the innermost group they
  //: are in (groups nest, `wbGroupChain`), and a group left with one member is
  //: no group (a lone member would still pull a click onto itself alone).
  function wbRemoveFromGroup() {
    return wbRecordGesture(async () => {
      const leaving = wbFmtEntries().filter((e) => e.item.group_id);
      if (!leaving.length) return;
      const rows = [];
      for (const e of leaving) {
        const chain = wbGroupChain(e.item);
        chain.pop();
        e.item.group_id = chain.length ? chain.join(WB_GROUP_SEP) : null;
        rows.push({ kind: e.kind, item: e.item });
      }
      wbDropLoneGroups(rows);
      await wbSaveMany(rows);
      wbAnnounce("Removed from the group.");
      wbUpdateContextBar();
    });
  }

  //: Each group id held by one item only is taken off it; the items it changed
  //: go onto `rows`, which the caller saves once with the rest.
  function wbDropLoneGroups(rows) {
    const all = wbItemsWithGroupPrefix([]);
    const count = new Map();
    for (const { item } of all) for (const seg of wbGroupChain(item)) count.set(seg, (count.get(seg) || 0) + 1);
    for (const { kind, item } of all) {
      const chain = wbGroupChain(item);
      const kept = chain.filter((seg) => count.get(seg) > 1);
      if (kept.length === chain.length) continue;
      item.group_id = kept.length ? kept.join(WB_GROUP_SEP) : null;
      rows.push({ kind, item });
    }
  }

  //: Copy size and Paste size (draw.io's Alt+Shift+F and V): the width and height
  //: of one item, put on every selected one. A connector has no box.

  function wbCopySize() {
    const [entry] = wbFmtEntries();
    if (!entry?.bbox) {
      toast("Select a shape, note or picture to copy its size.");
      return;
    }
    wbFmtState.sizeClip = { w: Math.round(entry.bbox.maxX - entry.bbox.minX), h: Math.round(entry.bbox.maxY - entry.bbox.minY) };
    wbAnnounce(`Size ${wbFmtState.sizeClip.w} by ${wbFmtState.sizeClip.h} copied.`);
  }

  function wbPasteSize() {
    if (!wbFmtState.sizeClip) {
      toast("Copy a size first.");
      return Promise.resolve();
    }
    const clip = wbFmtState.sizeClip;
    return wbRecordGesture(async () => {
      const entries = wbFmtEntries().filter((e) => !wbIsLocked(e.kind, e.item) && e.bbox && wbFmtKind(e) !== "topic");
      const rows = [];
      for (const e of entries) {
        for (const [dim, target, size] of [["width", Math.max(8, clip.w), e.bbox.maxX - e.bbox.minX], ["height", Math.max(8, clip.h), e.bbox.maxY - e.bbox.minY]]) {
          if (size > 0 && Math.abs(size - target) >= 0.5) wbSizeItemTo(e, dim, target, target / size, rows);
        }
      }
      await wbSaveMany(rows);
      wbAnnounce(`Size ${clip.w} by ${clip.h} pasted.`);
    }).then(() => wbScheduleRender());
  }

  //: Copy data and Paste data (draw.io's Alt+Shift+B and E): the custom properties
  //: (`data.props`), tooltip (`tip`) and link of one item put on every selected one, as one
  //: Undo step. A paste replaces what the target had, as the Data tab does when you retype it.
  wbFmtState.dataClip = null;
  wbFmtState.dataKeys = (() => {
    //: What Copy data takes from one item: its properties, its tooltip (draw.io's note) and its link.
    function read(entry) {
      const data = entry.kind === "sketch" ? wbFmtSketch(entry) : entry.item.data || {};
      const clip = {};
      if (data?.props && typeof data.props === "object" && Object.keys(data.props).length) clip.props = { ...data.props };
      if (typeof data?.tip === "string" && data.tip) clip.tip = data.tip;
      const link = wbItemLink(entry.kind, entry.item);
      if (link) clip.link = link;
      return clip;
    }
    function copy() {
      const [entry] = wbFmtEntries();
      const clip = entry ? read(entry) : {};
      if (!Object.keys(clip).length) {
        toast("That item has no data to copy.");
        return;
      }
      wbFmtState.dataClip = clip;
      const n = Object.keys(clip.props || {}).length;
      const parts = [n ? (n === 1 ? "1 property" : `${n} properties`) : "", clip.tip ? "the tooltip" : "", clip.link ? "the link" : ""].filter(Boolean);
      wbAnnounce(`Data copied: ${parts.join(", ")}.`);
    }
    //: A paste replaces what the target had for each part the copy held; the tooltip goes only where the item has the field.
    function paste() {
      if (!wbFmtState.dataClip) {
        toast("Copy an item's data first.");
        return Promise.resolve();
      }
      const clip = wbFmtState.dataClip;
      return wbFmtApply("props", (entry, kind) => {
        const patch = {};
        if (clip.props) patch.props = { ...clip.props };
        if (clip.tip && (WB_FMT_FIELDS[kind] || []).includes("tip")) patch.tip = clip.tip;
        if (clip.link && wbTakesLink(entry.kind, entry.item)) patch.link = clip.link;
        return patch;
      }, "Data pasted.");
    }
    //: draw.io's Alt+Shift+T (edit tooltip): the Data tab, on its Tooltip field when the selection has one (WB_FMT_FIELDS "tip").
    function tooltip() {
      wbFormatOpen("data", { focus: false });
      const field = document.getElementById("wb-fmt-tip");
      if (field && !field.closest("[data-fmt]")?.hidden) field.focus();
      else toast("That item has no tooltip. Shapes, lines and connectors do.");
    }
    return { copy, paste, tooltip };
  })();

  //: Swap size (draw.io's `swap`): two selected items trade their widths and heights, as one Undo step.
  wbFmtState.swapSize = function wbSwapSize() {
    const entries = wbFmtEntries().filter((e) => !wbIsLocked(e.kind, e.item) && e.bbox && wbFmtKind(e) !== "topic");
    if (entries.length !== 2) {
      toast("Select two shapes, notes or pictures to swap their sizes.");
      return Promise.resolve();
    }
    const dims = entries.map((e) => ({ w: e.bbox.maxX - e.bbox.minX, h: e.bbox.maxY - e.bbox.minY }));
    return wbRecordGesture(async () => {
      const rows = [];
      entries.forEach((e, i) => {
        const other = dims[1 - i], own = dims[i];
        for (const [dim, target, size] of [["width", Math.max(8, other.w), own.w], ["height", Math.max(8, other.h), own.h]]) {
          if (size > 0 && Math.abs(size - target) >= 0.5) wbSizeItemTo(e, dim, target, target / size, rows);
        }
      });
      await wbSaveMany(rows);
      wbAnnounce("Sizes swapped.");
    }).then(() => wbScheduleRender());
  };

  //: How much a shape must grow for its words to fit: the factor on each axis,
  //: 1 when they already fit. The words' area scales with the shape, so the
  //: factor is the words' size over the area they have.
  function wbAutoSizeFactors(text, area) {
    const grow = (need, have) => (have > 0 && need > have + 0.5 ? need / have : 1);
    return { sx: grow(text.w, area.w), sy: grow(text.h, area.h) };
  }

  //: One shape grown until its words fit (never shrinks), from its top-left
  //: corner, keeping its proportions: the words wrap to the shape's width, so
  //: growing only the height made a diamond 733px tall for one sentence; both
  //: sides grow by the root of what is missing and the fit is measured again
  //: (a few rounds at most). Returns whether it changed. Run by the command
  //: and, on its own, when a label is typed into a shape: 80 characters in a
  //: 100x60 rectangle used to be drawn 160px tall across the border.
  async function wbGrowShapeToLabel(sketch) {
    //: Words set outside a shape (`label_pos`) are not inside it to be fitted.
    if (wbSketchParsedData(sketch)?.label_pos) return false;
    let changed = false;
    for (let round = 0; round < 4; round += 1) {
      const group = wbInstances.query(`.sketch-group[data-id="${sketch.id}"]`);
      const label = group?.querySelector(":scope > .sketch-label");
      const placed = label ? wbShapeLabelPlace(group, label) : null;
      const parsed = wbSketchParsedData(sketch);
      const bbox = parsed?.d ? wbPathBBox(parsed.d) : null;
      if (!placed || !bbox) break;
      const words = label.getBBox();
      const { sx, sy } = wbAutoSizeFactors({ w: words.width, h: words.height }, placed.area);
      if (sx === 1 && sy === 1) break;
      const f = Math.max(sx, Math.sqrt(sy), 1.05);
      await wbSaveSketchD(sketch, wbTransformPathD(parsed.d, { sx: f, sy: f, anchorX: bbox.minX, anchorY: bbox.minY }));
      changed = true;
      renderWhiteboardNow();
    }
    return changed;
  }

  //: Grow to fit: a shape taller (or wider, for one long word) until its words
  //: fit; a text box or a note card taller until its text does. Never shrinks.
  function wbAutoSizeSelection() {
    return wbRecordGesture(async () => {
      let grown = 0;
      const saves = [];
      for (const e of wbFmtEntries().filter((x) => !wbIsLocked(x.kind, x.item) && x.bbox)) {
        const kind = wbFmtKind(e);
        if (kind === "shape") {
          if (await wbGrowShapeToLabel(e.item)) grown += 1;
        } else if (kind === "text" || kind === "note") {
          const el = wbItemElement(e.kind, e.id);
          if (!el) continue;
          const current = e.item.height || el.offsetHeight;
          //: A text box's words are clipped inside their own element, so the
          //: element's height is the box's, not the words': the words' own
          //: scroll height plus the box's chrome. (`wbCardFitHeight` opens a
          //: note card up the same way; at phone width its answer for a text
          //: box was the clipped height.)
          const fit = el.querySelector(".wb-text-content") ? wbTextFitHeight(el) : wbCardFitHeight(el);
          if (!(fit > current + 1)) continue;
          e.item.height = Math.round(fit);
          saves.push({ kind: e.kind, item: e.item });
          grown += 1;
        }
      }
      await wbSaveMany(saves);
      wbAnnounce(grown ? "Grown to fit the words." : "Everything already fits.");
    }).then(() => wbScheduleRender());
  }

  //: Clear waypoints: a connector's bends (`points`, and the old single `bend`)
  //: go, and it runs the way its shape would on its own.
  function wbClearWaypoints() {
    return wbFmtApply("route", (entry) => {
      const parsed = wbFmtSketch(entry);
      return parsed?.points?.length || parsed?.bend ? { points: undefined, bend: undefined } : null;
    }, "Bends cleared.");
  }

  //: Reverse: a connector points the other way, a drawn arrow's heads swap ends.
  //: The patch for a connector, pure: both ends, their anchors and free points,
  //: the two cap marks and their sizes, the bends in the other order, a curve's
  //: bow to the other side and the label's place along the line mirrored.
  function wbReversedLinkFields(parsed) {
    const caps = wbLinkCaps(parsed);
    const bend = Number(parsed.bend);
    return {
      sourceId: parsed.targetId, targetId: parsed.sourceId,
      sourceKind: parsed.targetKind, targetKind: parsed.sourceKind,
      sourceAnchor: parsed.targetAnchor, targetAnchor: parsed.sourceAnchor,
      sourcePoint: parsed.targetPoint, targetPoint: parsed.sourcePoint,
      startCap: caps.endCap, endCap: caps.startCap, endStyle: undefined,
      startCapSize: caps.endSize || undefined, endCapSize: caps.startSize || undefined,
      points: parsed.points ? [...parsed.points].reverse() : undefined,
      bend: Number.isFinite(bend) && bend ? -bend : parsed.bend,
      label_t: parsed.label_t != null ? Math.round((1 - wbLinkLabelT(parsed)) * 100) / 100 : undefined,
    };
  }

  function wbReverseSelection() {
    return wbRecordGesture(async () => {
      let turned = 0;
      const rows = [];
      for (const e of wbFmtEntries().filter((x) => x.kind === "sketch" && !wbIsLocked(x.kind, x.item))) {
        const kind = wbFmtKind(e);
        const parsed = wbFmtSketch(e);
        let patch = null;
        if (kind === "link") {
          patch = wbReversedLinkFields(parsed);
        } else if (kind === "arrow") {
          const caps = wbSketchCaps(parsed);
          patch = wbFmtCapFields("arrow", parsed, { startCap: caps.endCap, endCap: caps.startCap, startSize: caps.endSize, endSize: caps.startSize });
        }
        if (!patch || !wbSketchSetProps(e.item, patch)) continue;
        rows.push({ kind: "sketch", item: e.item });
        turned += 1;
      }
      await wbSaveMany(rows);
      if (turned) wbAnnounce("Reversed.");
      else toast("Select a connector or an arrow to reverse it.");
    }).then(() => wbScheduleRender());
  }

  //: --- The hand-drawn look (Excalidraw's; canvasdepth2) ---------------------
  //:
  //: A board option (`background.rough`) or an item's own `rough`, over it.
  //: Each line is sampled along its length, given a slow wobble from a
  //: generator seeded by the item's id, and drawn twice, so a shape looks the
  //: same on every render and every machine. The freehand pen and the
  //: highlighter are already by hand; a map's lines keep the map's look.
  const WB_ROUGH_CACHE = new Map();
  const WB_ROUGH_STEP = 6;

  function wbDrawsRough(data, mapLine) {
    if (!data || mapLine || data.shape === "draw" || data.shape === "highlighter" || wbIsMap()) return false;
    return typeof data.rough === "boolean" ? data.rough : wbBoardBackground().rough === true;
  }

  //: mulberry32: small, fast and the same everywhere.
  function wbRoughRandom(seed) {
    let a = seed >>> 0;
    return () => {
      a = (a + 0x6d2b79f5) >>> 0;
      let t = a;
      t = Math.imul(t ^ (t >>> 15), t | 1);
      t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  function wbRoughProbe() {
    let probe = document.getElementById("wb-rough-probe");
    if (!probe) {
      const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
      svg.setAttribute("aria-hidden", "true");
      svg.classList.add("wb-rough-probe");
      probe = document.createElementNS("http://www.w3.org/2000/svg", "path");
      probe.id = "wb-rough-probe";
      svg.append(probe);
      document.body.append(svg);
    }
    return probe;
  }

  //: Points through a Catmull-Rom spline, as cubic Béziers.
  function wbRoughSpline(points) {
    const f = (n) => Math.round(n * 10) / 10;
    let d = `M${f(points[0][0])} ${f(points[0][1])}`;
    for (let i = 0; i < points.length - 1; i += 1) {
      const p0 = points[Math.max(0, i - 1)];
      const p1 = points[i];
      const p2 = points[i + 1];
      const p3 = points[Math.min(points.length - 1, i + 2)];
      d += `C${f(p1[0] + (p2[0] - p0[0]) / 6)} ${f(p1[1] + (p2[1] - p0[1]) / 6)} ${f(p2[0] - (p3[0] - p1[0]) / 6)} ${f(p2[1] - (p3[1] - p1[1]) / 6)} ${f(p2[0])} ${f(p2[1])}`;
    }
    return d;
  }

  function wbRoughD(d, seed) {
    if (!d) return d;
    const key = `${seed}|${d}`;
    const hit = WB_ROUGH_CACHE.get(key);
    if (hit) return hit;
    const probe = wbRoughProbe();
    const rand = wbRoughRandom(Number(seed) * 2654435761 || 1);
    //: Each subpath on its own, or the sampler would join them; a relative
    //: `m` cannot be split safely, so such a path is sampled whole.
    const parts = /m/.test(d) ? [d] : d.split(/(?=M)/).filter((part) => part.trim());
    let out = "";
    for (const part of parts) {
      probe.setAttribute("d", part);
      const total = probe.getTotalLength();
      if (!(total > 1)) {
        out += part;
        continue;
      }
      const n = Math.max(6, Math.min(240, Math.round(total / WB_ROUGH_STEP)));
      const points = [];
      for (let i = 0; i <= n; i += 1) {
        const p = probe.getPointAtLength((total * i) / n);
        points.push([p.x, p.y]);
      }
      for (let pass = 0; pass < 2; pass += 1) {
        const amp = Math.min(2.4, 0.9 + total / 700) * (pass ? 1.25 : 1);
        const knots = Array.from({ length: Math.ceil(n / 5) + 2 }, () => [(rand() - 0.5) * 2 * amp, (rand() - 0.5) * 2 * amp]);
        out += wbRoughSpline(points.map(([x, y], i) => {
          const at = i / 5;
          const k = Math.floor(at);
          const t = at - k;
          const s = t * t * (3 - 2 * t);
          return [x + knots[k][0] + (knots[k + 1][0] - knots[k][0]) * s, y + knots[k][1] + (knots[k + 1][1] - knots[k][1]) * s];
        }));
      }
    }
    if (WB_ROUGH_CACHE.size > 4000) WB_ROUGH_CACHE.clear();
    WB_ROUGH_CACHE.set(key, out);
    return out;
  }
  Object.assign(kit, { WB_FMT_FIELDS, wbFmtAlphaKeys, wbFmtApply, wbFmtEntries, wbFmtFillFirst, wbFmtKind, wbFmtSketch, wbFmtState, wbFmtValue, wbFormatOpen, wbFormatSyncSoon });
  Object.assign(window, { wbFmtState, wbFmtEntries, wbFmtKind, wbFmtSketch, wbFmtValue, wbFmtApply, wbFmtBox, wbFmtSizeAxis, wbFmtFlip, wbSetLinkRoute, wbFormatOpen, wbFormatClose, wbFormatToggle, wbFormatSyncSoon, wbFmtShowMixed, wbFormatSync, WB_TEXT_LOOK_KEYS, wbToggleLabelFit, wbClearTextFormat, wbStepFontSize, wbTurnSelection, wbRemoveFromGroup, wbCopySize, wbPasteSize, wbGrowShapeToLabel, wbAutoSizeSelection, wbClearWaypoints, wbReverseSelection, wbDrawsRough, wbRoughD });
})();
