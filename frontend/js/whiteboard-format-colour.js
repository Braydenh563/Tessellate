// whiteboard-format-colour.js: the colour state, swatches and the colour well, out of whiteboard-format.js (L-world-class-914 size cap).
// Classic script, wrapped; loads right after whiteboard-format-table.js, sharing the `window.WbFormatKit` kit.

(() => {
  const kit = window.WbFormatKit;
  const { WB_FMT_FIELDS, wbFmtApply, wbFmtEntries, wbFmtKind, wbFmtValue, wbFormatSyncSoon } = kit;

  //: --- The colour well (the owner, 2026-10-11) ------------------------------
  //:
  //: "it is difficult to change the border and fill colour to the same colour
  //: or a different one. can there be like a recent colours set in the colour
  //: picker popups?" Every board colour field (`.wb-color-picker`: a shape's
  //: fill and border, a line's ink, a text box's, the drawing colour on the
  //: rail) opens this popover instead of the browser's dialog: what it is
  //: setting at the top; for a fill and its border, the two side by side with
  //: Same as and Swap; the last eight colours picked on this device; the board
  //: colours; a hex box and R, G, B boxes; an Opacity row; and take a colour
  //: from the board or the screen. The browser's dialog is not used. A pick is written by the field's own `change` handler,
  //: so it is the one Undo step it always was.
  const WB_RECENT_COLOURS_KEY = "wb-recent-colours";
  const WB_RECENT_COLOURS_MAX = 8;
  //: The twelve category hues (each reads on both themes) with ink, two greys
  //: and white, as two rows of eight.
  const WB_COLOUR_SWATCHES = {
    ink: "#1f2430", grey: "#8a8f98", silver: "#d0d4dc", white: "#ffffff",
    red: "#da5252", orange: "#ba6d36", amber: "#9e7c17", lime: "#6d8a14",
    green: "#15952b", teal: "#159172", cyan: "#178ca3", blue: "#387fe3",
    indigo: "#6a74ea", violet: "#9b63e9", magenta: "#d332e2", pink: "#ce5591",
  };
  //: A fill and the border it sits in: wherever one is edited, the other is
  //: one press away. `on` is the field saying the fill is on at all.
  const WB_COLOUR_PAIRS = [
    { fill: "wb-prop-shapefill", border: "wb-prop-color", on: "wb-prop-shapefill-on", selection: true, shape: true },
    { fill: "wb-fmt-fill", border: "wb-fmt-stroke", on: "wb-fmt-fill-on", selection: true },
    { fill: "wb-prop-bg", border: "wb-prop-border", selection: true },
    { fill: "wb-fill-color", border: "wb-rail-ink", on: "wb-fill-on" },
  ];
  const wbColourState = { menu: null, input: null, eyedrop: false, swallowClick: false, takeBorder: false };

  function wbRecentColours() {
    try {
      const list = prefs.json(WB_RECENT_COLOURS_KEY, []);
      return Array.isArray(list) ? list.filter((c) => /^#[0-9a-f]{6}$/.test(c)).slice(0, WB_RECENT_COLOURS_MAX) : [];
    } catch {
      return [];
    }
  }

  function wbRememberColour(colour) {
    const hex = wbHexOf(colour);
    if (!hex) return;
    const list = [hex, ...wbRecentColours().filter((c) => c !== hex)].slice(0, WB_RECENT_COLOURS_MAX);
    try {
      prefs.set(WB_RECENT_COLOURS_KEY, JSON.stringify(list));
    } catch {
      /* a private window: the row starts empty next time */
    }
  }

  //: Any CSS colour as `#rrggbb`, or null: the canvas reads it the way the
  //: browser paints it, names and `rgb()` included.
  function wbHexOf(colour) {
    const text = String(colour || "").trim().toLowerCase();
    if (/^#[0-9a-f]{6}$/.test(text)) return text;
    if (/^#[0-9a-f]{3}$/.test(text)) return `#${[...text.slice(1)].map((c) => c + c).join("")}`;
    if (!text || text === "transparent" || text === "none") return null;
    const m = /^rgba?\(\s*(\d+)[\s,]+(\d+)[\s,]+(\d+)(?:[\s,/]+([\d.]+%?))?\s*\)$/.exec(text);
    if (m) {
      if (m[4] !== undefined && parseFloat(m[4]) === 0) return null;
      return `#${[m[1], m[2], m[3]].map((n) => Number(n).toString(16).padStart(2, "0")).join("")}`;
    }
    const ctx = (wbHexOf.ctx ||= document.createElement("canvas").getContext("2d"));
    ctx.fillStyle = "#000001";
    ctx.fillStyle = text;
    return ctx.fillStyle === "#000001" ? null : wbHexOf(ctx.fillStyle);
  }

  //: What a field sets, in words, read off the selection where the field is
  //: shared (the bar's ink is a border on a shape and a line's colour on a line).
  function wbColourName(input) {
    if (input.id === "wb-prop-color" || input.id === "wb-fmt-stroke") {
      const kinds = new Set(wbFmtEntries().map(wbFmtKind));
      if (input.id === "wb-prop-color" && kinds.has("text")) return "Text colour";
      return kinds.size && [...kinds].every((k) => k === "shape" || k === "text") ? "Border colour" : "Line colour";
    }
    return { "wb-prop-shapefill": "Fill colour", "wb-fmt-fill": "Fill colour", "wb-prop-bg": "Fill colour", "wb-prop-border": "Border colour",
      "wb-fill-color": "Fill for new shapes", "wb-rail-ink": "Drawing colour", "wb-fmt-ink": "Text colour" }[input.id]
      || input.getAttribute("aria-label") || "Colour";
  }

  function wbColourPairOf(input) {
    const pair = WB_COLOUR_PAIRS.find((p) => p.fill === input.id || p.border === input.id);
    if (!pair) return null;
    //: The bar's ink is a border only when a shape is what is selected.
    if (pair.shape && wbFmtEntries().some((e) => wbFmtKind(e) !== "shape")) return null;
    if (pair.selection && !wbFmtEntries().length) return null;
    const fill = document.getElementById(pair.fill), border = document.getElementById(pair.border);
    return fill && border ? { ...pair, fillEl: fill, borderEl: border } : null;
  }

  //: `aria-expanded` belongs to a button; a colour field (`input[type=color]`) is not
  //: allowed it or `aria-haspopup` (axe aria-allowed-attr, BD4), so only a button gets it.
  function wbWellExpanded(el, open) {
    if (el.type !== "color") el.setAttribute("aria-expanded", String(open));
  }

  //: Writes a colour into a field as a pick would: its own handlers save it.
  function wbSetColourField(input, colour) {
    const hex = wbHexOf(colour);
    if (!hex || !input) return;
    input.value = hex;
    input.dispatchEvent(new Event("input", { bubbles: true }));
    input.dispatchEvent(new Event("change", { bubbles: true }));
  }

  //: **Fill and border together, as one Undo step** (Same as, Swap): on the
  //: selection the pair belongs to, every shape and text box in it at once,
  //: each from its own colours (two shapes made "same as fill" keep their two
  //: fills). `how` is "border-from-fill", "fill-from-border" or "swap"; an
  //: item with no fill has nothing to give its border, so those two pass it.
  async function wbWriteColourPair(pair, how) {
    const pick = (fill, border) => ({
      "border-from-fill": { border: fill },
      "fill-from-border": { fill: border },
      swap: { fill: border, border: fill },
    })[how];
    if (!pair.selection) {
      const { fill, border } = pick(pair.fillEl.value, pair.borderEl.value);
      if (fill) wbSetColourField(pair.fillEl, fill);
      if (border) wbSetColourField(pair.borderEl, border);
      return;
    }
    const entries = wbFmtEntries().filter((e) => !wbIsLocked(e.kind, e.item));
    const used = new Set();
    await wbRecordGesture(async () => {
      const saves = [];
      for (const entry of entries) {
        const kind = wbFmtKind(entry);
        if (kind !== "shape" && kind !== "text") continue;
        if (how !== "fill-from-border" && !wbFmtValue(entry, "fill-on")) continue;
        const { fill, border } = pick(wbFmtValue(entry, "fill"), wbFmtValue(entry, "stroke"));
        for (const colour of [fill, border]) if (colour) used.add(colour);
        if (entry.kind === "sketch") {
          if (wbSketchSetProps(entry.item, { ...(fill ? { fill, fillOpacity: 1 } : {}), ...(border ? { color: border } : {}) })) saves.push({ kind: "sketch", item: entry.item });
        } else {
          entry.item.data = { ...entry.item.data, ...(fill ? { bg: fill } : {}), ...(border ? { border_color: border } : {}) };
          saves.push({ kind: "object", item: entry.item });
        }
      }
      await wbSaveMany(saves);
    });
    for (const colour of used) wbRememberColour(colour);
    wbScheduleRender();
    wbUpdateContextBar();
    wbFormatSyncSoon();
  }

  function wbColourMenu() {
    if (wbColourState.menu) return wbColourState.menu;
    const menu = document.createElement("div");
    menu.className = "action-menu wb-colour-menu hidden";
    menu.id = "wb-colour-menu";
    menu.setAttribute("role", "dialog");
    menu.addEventListener("keydown", (e) => {
      if (e.key !== "Escape") return;
      e.preventDefault();
      e.stopPropagation();
      if (wbColourState.eyedrop) kit.wbStopEyedrop();
      else closeActionMenus();
    });
    //: Closed by anything (a pick, outside, Escape, another menu): the
    //: eyedropper goes with it.
    new MutationObserver(() => {
      if (menu.classList.contains("hidden")) {
        kit.wbStopEyedrop();
        for (const el of document.querySelectorAll(".wb-colour-target")) {
          el.classList.remove("wb-colour-target");
          wbWellExpanded(el, false);
        }
      }
    }).observe(menu, { attributes: true, attributeFilter: ["class"] });
    document.body.appendChild(menu);
    wbColourState.menu = menu;
    return menu;
  }

  function wbColourButton(icon, words, title, run) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "ghost small";
    button.title = title;
    const glyph = document.createElement("i");
    glyph.className = `ph ph-${icon} ph-lead`;
    glyph.setAttribute("aria-hidden", "true");
    const label = document.createElement("span");
    label.textContent = words;
    button.append(glyph, label);
    button.addEventListener("click", run);
    return button;
  }

  function wbColourHeading(words) {
    const head = document.createElement("p");
    head.className = "wb-colour-section";
    head.textContent = words;
    return head;
  }

  //: **The colour kit** (INBOX 1685): what the colour popover and the Filled
  //: switch share, behind one name so the shared scope grows by one rather than
  //: nine. `parse` reads a pasted colour, `fillIsOn`, `fillToggle` and
  //: `fillColour` are the one rule for a fill (bar and Format panel alike),
  //: `setAlpha` the one opacity setter, `opacity` and `fields` the popover's rows.
  const wbColour = (() => {
    //: What a person may paste into the popover's colour field, as `{hex, alpha}`
    //: (alpha null when the text carries none) or null: #rgb, #rgba, #rrggbb,
    //: #rrggbbaa (the # optional), rgb()/rgba() and hsl()/hsla() in the comma or
    //: the space form, three bare numbers, and any name the browser knows.
    function wbColourParse(text) {
      const t = String(text || "").trim().toLowerCase();
      if (!t) return null;
      const two = (n) => Math.round(n * 100) / 100;
      const byte = (n) => Math.max(0, Math.min(255, Math.round(n)));
      const hexOf = (r, g, b) => `#${[r, g, b].map((n) => byte(n).toString(16).padStart(2, "0")).join("")}`;
      const hexForm = /^#?([0-9a-f]{3,4}|[0-9a-f]{6}|[0-9a-f]{8})$/.exec(t);
      if (hexForm) {
        const h = hexForm[1].length <= 4 ? [...hexForm[1]].map((c) => c + c).join("") : hexForm[1];
        return { hex: `#${h.slice(0, 6)}`, alpha: h.length === 8 ? two(parseInt(h.slice(6), 16) / 255) : null };
      }
      const call = /^(rgba?|hsla?)\(\s*([^)]*?)\s*\)$/.exec(t);
      const bare = /^\d+(?:\.\d+)?[\s,]+\d+(?:\.\d+)?[\s,]+\d+(?:\.\d+)?$/.test(t);
      if (call || bare) {
        const parts = (call ? call[2] : t).split(/[\s,/]+/).filter(Boolean);
        const num = (p, scale) => (p.endsWith("%") ? (parseFloat(p) / 100) * scale : parseFloat(p));
        if (parts.length < 3 || parts.length > 4 || parts.slice(0, 3).some((p) => !Number.isFinite(parseFloat(p)))) return null;
        let alpha = null;
        if (parts[3] !== undefined) {
          alpha = num(parts[3], 1);
          if (!Number.isFinite(alpha)) return null;
          alpha = two(Math.max(0, Math.min(1, alpha)));
        }
        if (call && call[1].startsWith("hsl")) {
          const h = (((parseFloat(parts[0]) % 360) + 360) % 360) / 60;
          const s = Math.max(0, Math.min(1, num(parts[1], 1)));
          const l = Math.max(0, Math.min(1, num(parts[2], 1)));
          const c = (1 - Math.abs(2 * l - 1)) * s;
          const x = c * (1 - Math.abs((h % 2) - 1));
          const [r, g, b] = [[c, x, 0], [x, c, 0], [0, c, x], [0, x, c], [x, 0, c], [c, 0, x]][Math.min(5, Math.floor(h))];
          const m = l - c / 2;
          return { hex: hexOf((r + m) * 255, (g + m) * 255, (b + m) * 255), alpha };
        }
        return { hex: hexOf(num(parts[0], 255), num(parts[1], 255), num(parts[2], 255)), alpha };
      }
      const named = wbHexOf(t);
      return named ? { hex: named, alpha: null } : null;
    }

    //: **Is the fill showing, and what flips it** (INBOX 1685: "I unticked filled
    //: and it switched to blue"). Filled off used to delete the colour, so the
    //: swatch fell back to the default and Filled on took that. Now off only makes
    //: the fill see-through (opacity 0, the colour kept) and on brings the same
    //: colour back, for a drawn shape (`fill`/`fillOpacity`), a text box
    //: (`bg`/`bg_alpha`) and a diagram (its accent, `bg_alpha`) alike.
    function wbFillIsOn(kind, data) {
      const d = data || {};
      if (kind === "sketch") return Boolean(d.fill) && d.fillOpacity !== 0;
      if (kind === "diagram") return d.bg_alpha !== 0;
      return Boolean(d.bg) && d.bg !== "transparent" && d.bg_alpha !== 0;
    }

    function wbFillTogglePatch(kind, data, on, fallback) {
      const d = data || {};
      if (kind === "diagram") return { bg_alpha: on ? undefined : 0 };
      const hasColour = kind === "sketch" ? Boolean(d.fill) : Boolean(d.bg) && d.bg !== "transparent";
      if (!on) return hasColour ? (kind === "sketch" ? { fillOpacity: 0 } : { bg_alpha: 0 }) : {};
      if (kind === "sketch") return { fill: d.fill || fallback, fillOpacity: d.fillOpacity > 0 ? d.fillOpacity : 1 };
      return { bg: hasColour ? d.bg : fallback, bg_alpha: d.bg_alpha > 0 ? d.bg_alpha : undefined };
    }

    //: A new fill colour keeps the opacity the fill already had (a 50% fill stays
    //: 50% when its colour changes) and only brings a hidden fill (opacity 0) back.
    function wbFillColourPatch(kind, data, colour) {
      const d = data || {};
      if (kind === "sketch") return { fill: colour, fillOpacity: d.fillOpacity > 0 ? d.fillOpacity : 1 };
      if (kind === "diagram") return { bg: colour };
      return { bg: colour, bg_alpha: d.bg_alpha > 0 ? d.bg_alpha : undefined };
    }

    //: **One setter for the three opacities** a colour can have: the fill's, the
    //: line's and the text's. The Format panel's sliders and the colour popover's
    //: Opacity row both call it, so the two cannot disagree. A fill's opacity on a
    //: shape with no fill yet fills it first; 0 is a real answer.
    function wbFmtSetAlpha(field, pct) {
      if (field === "inkalpha") {
        const v = Math.max(10, pct);
        return wbFmtApply("text", (entry, kind) => (kind === "shape" ? { label_alpha: v >= 100 ? undefined : v / 100 } : { text_alpha: v >= 100 ? undefined : v / 100 }), `Text opacity ${v}%.`);
      }
      if (field === "fillalpha") return wbFmtApply("fillalpha", (entry) => ({ ...kit.wbFmtFillFirst(entry), [kit.wbFmtAlphaKeys(entry).fill]: pct / 100 }), `Fill ${pct}% solid.`);
      return wbFmtApply("strokealpha", (entry) => {
        const key = kit.wbFmtAlphaKeys(entry).line;
        return { [key]: key === "opacity" && pct >= 100 ? undefined : pct / 100 };
      }, `Line ${pct}% solid.`);
    }

    //: **Which opacity a colour field owns** (INBOX 1685: "I cant find where to
    //: change the transparency in the colours"). A fill colour has the fill's, a
    //: line or border colour the line's, a text colour the text's, the tool's fill
    //: the new shapes'. A field with none (the pen's ink, a gradient's end) shows
    //: no Opacity row rather than a dead one.
    const WB_COLOUR_ALPHA = {
      "wb-fmt-fill": "fillalpha", "wb-prop-shapefill": "fillalpha", "wb-prop-bg": "fillalpha",
      "wb-fmt-stroke": "strokealpha", "wb-prop-color": "strokealpha", "wb-prop-border": "strokealpha",
      "wb-fmt-ink": "inkalpha", "wb-fill-color": "toolfill",
    };

    function wbColourAlphaOf(input) {
      let field = WB_COLOUR_ALPHA[input.id];
      if (field === "strokealpha" && input.id === "wb-prop-color" && wbColourName(input) === "Text colour") field = "inkalpha";
      if (field === "toolfill") return document.getElementById("wb-fill-opacity") ? { field, value: () => Number(window.currentFillOpacity ?? 100) } : null;
      if (!field) return null;
      const takes = field === "inkalpha" ? "text" : field;
      const [first] = wbFmtEntries().filter((e) => (WB_FMT_FIELDS[wbFmtKind(e)] || []).includes(takes));
      return first ? { field, value: () => wbFmtValue(first, field) } : null;
    }

    //: The Opacity row: a slider and a number box that move together, named where
    //: the colour is set. Dragging previews in the number; letting go saves, as
    //: the Format panel's sliders do.
    function wbColourOpacity(input) {
      const own = wbColourAlphaOf(input);
      if (!own) return null;
      const row = document.createElement("div");
      row.className = "wb-colour-opacity";
      const label = document.createElement("span");
      label.className = "wb-colour-label";
      label.textContent = "Opacity";
      const slider = document.createElement("input");
      slider.type = "range";
      slider.min = "0";
      slider.max = "100";
      slider.step = "5";
      slider.setAttribute("aria-label", "Opacity");
      const box = document.createElement("input");
      box.type = "number";
      box.min = "0";
      box.max = "100";
      box.step = "1";
      box.setAttribute("aria-label", "Opacity percent");
      const unit = document.createElement("span");
      unit.className = "wb-colour-label";
      unit.textContent = "%";
      const show = (pct) => {
        slider.value = String(pct);
        box.value = String(pct);
      };
      const save = (raw) => {
        //: A cleared box is "no answer", not 0%: put the shown value back.
        if (String(raw).trim() === "") return show(slider.value);
        const pct = Math.max(own.field === "inkalpha" ? 10 : 0, Math.min(100, Math.round(Number(raw))));
        if (!Number.isFinite(pct)) return show(slider.value);
        show(pct);
        if (own.field === "toolfill") {
          const tool = document.getElementById("wb-fill-opacity");
          tool.value = String(pct);
          tool.dispatchEvent(new Event("input", { bubbles: true }));
        } else {
          wbFmtSetAlpha(own.field, pct);
        }
      };
      slider.addEventListener("input", () => {
        box.value = slider.value;
      });
      slider.addEventListener("change", () => save(slider.value));
      box.addEventListener("change", () => save(box.value));
      show(Math.max(0, Math.min(100, Math.round(own.value() ?? 100))));
      row.append(label, slider, box, unit);
      row.setValue = save;
      return row;
    }

    //: **Type or paste a colour** (INBOX 1685: "easier to enter custom rgb or hex
    //: codes"): a hex box that takes anything `wbColourParse` does, and R, G, B
    //: boxes. A change sets the field as a pick does and keeps the popover open,
    //: so the next number can follow; `onAlpha` is called when the paste carried
    //: an opacity (#rrggbbaa, rgba(), hsla()). Bad text is said, never ignored.
    function wbColourFields(input, onAlpha) {
      const wrap = document.createElement("div");
      wrap.className = "wb-colour-fields";
      const chip = document.createElement("span");
      chip.className = "wb-colour-chip";
      chip.setAttribute("aria-hidden", "true");
      const box = (word, full, extra) => {
        const label = document.createElement("label");
        label.className = `wb-colour-field ${extra}`;
        const text = document.createElement("span");
        text.className = "wb-colour-label";
        text.textContent = word;
        const field = document.createElement("input");
        field.setAttribute("aria-label", full);
        label.append(text, field);
        return { label, field };
      };
      const hex = box("Hex", "Hex", "wb-colour-hex");
      hex.field.type = "text";
      hex.field.placeholder = "#3355ff";
      hex.field.spellcheck = false;
      hex.field.autocomplete = "off";
      hex.field.title = "Paste #rgb, #rrggbb, rgb() or hsl()"; hex.field.setAttribute("aria-description", "Paste #rgb, #rrggbb, #rrggbbaa, rgb() or hsl()");
      const channels = [box("R", "Red", "wb-colour-num"), box("G", "Green", "wb-colour-num"), box("B", "Blue", "wb-colour-num")];
      for (const channel of channels) {
        Object.assign(channel.field, { type: "number", min: "0", max: "255", step: "1" });
      }
      const hint = document.createElement("p");
      hint.className = "muted empty-line wb-colour-hint hidden";
      hint.setAttribute("role", "status");
      hint.textContent = "Not a colour. Try #3355ff, rgb(51 85 255) or hsl(228 100% 60%).";
      const paint = (colour) => {
        chip.style.setProperty("--swatch", colour);
        hex.field.value = colour;
        colour.slice(1).match(/../g).forEach((pair, i) => {
          channels[i].field.value = String(parseInt(pair, 16));
        });
        hex.field.removeAttribute("aria-invalid");
        hint.classList.add("hidden");
      };
      wrap.commit = (colour, alpha) => {
        const ok = wbHexOf(colour);
        if (!ok) return;
        wbSetColourField(input, ok);
        paint(ok);
        if (alpha != null) onAlpha?.(alpha);
      };
      hex.field.addEventListener("change", () => {
        const parsed = wbColourParse(hex.field.value);
        if (!parsed) {
          hex.field.setAttribute("aria-invalid", "true");
          hint.classList.remove("hidden");
          return;
        }
        wrap.commit(parsed.hex, parsed.alpha);
      });
      //: A paste is complete when it lands: no Enter needed.
      hex.field.addEventListener("paste", () => setTimeout(() => hex.field.dispatchEvent(new Event("change")), 0));
      for (const channel of channels) {
        channel.field.addEventListener("change", () => {
          //: A blank or non-number box puts the colour back; it is not 0.
          const raw = channels.map((c) => c.field.value.trim());
          if (raw.some((v) => v === "" || !Number.isFinite(Number(v)))) return paint(wbHexOf(input.value) || "#000000");
          const parts = raw.map((v) => Math.max(0, Math.min(255, Math.round(Number(v)))));
          wrap.commit(`#${parts.map((n) => n.toString(16).padStart(2, "0")).join("")}`);
        });
      }
      paint(wbHexOf(input.value) || "#000000");
      wrap.append(chip, hex.label, ...channels.map((c) => c.label), hint);
      return wrap;
    }

    //: The notebook's saved palettes ("Save these colours as a palette") as `{name, colours}`: real
    //: hex colours only, lower-cased, no repeats, none empty, at most eight (the popover is not a library).
    function wbColourPaletteList(entries) {
      const out = [];
      for (const entry of entries || []) {
        if (entry?.kind !== "palette" || out.length >= 8) continue;
        const colours = [...new Set((entry.payload?.colours || []).filter((c) => /^#[0-9a-f]{6}$/i.test(c)).map((c) => c.toLowerCase()))];
        if (colours.length) out.push({ name: String(entry.name || "").trim() || "Palette", colours });
      }
      return out;
    }

    //: A box the popover holds for the saved palettes, one labelled row of swatches each. The library
    //: index is fetched here when the Library panel has not (`/board-library`, one small request), and
    //: the rows fill in when it lands, if the popover is still showing.
    function wbColourPalettes(pick, current) {
      const box = document.createElement("div");
      box.className = "wb-colour-palettes";
      const fill = () => {
        for (const { name, colours } of wbColourPaletteList(wbLibState.lib?.items)) {
          const row = swatchPicker({ label: `${name} palette`, value: colours.includes(current) ? current : null, palette: Object.fromEntries(colours.map((c) => [c, c])), none: null, onChoose: pick });
          row.title = name;
          box.append(wbColourHeading(name), row);
        }
      };
      //: `swatchPicker` lives in the categories bundle, which a board may open before.
      const lib = wbLibState.lib ? Promise.resolve(wbLibState.lib) : apiJson("/board-library").then((got) => (wbLibState.lib = wbLibState.lib || got));
      Promise.all([ensureModule("categories"), lib]).then(fill).catch(() => {}).then(() => seeds(box, pick, current));
      return box;
    }

    //: draw.io's two seed sets for the swatch box, under the saved palettes: its 24 preset colours and a
    //: 40-colour grid (ten greys, then pastel, mid and strong rings), hex without the hash.
    const SEEDS = {
      "Preset colours": "e6d0de cda2be b5739d e1d5e7 c3abd0 a680b8 d4e1f5 a9c4eb 7ea6e0 d5e8d4 9ac7bf 67ab9f b9e0a5 97d077 fff2cc ffe599 ffd966 fff4c3 ffce9f ffb570 f8cecc f19c99 ea6b66 b85450",
      "More colours": "ffffff e6e6e6 cccccc b3b3b3 999999 808080 666666 4d4d4d 333333 000000 ffcccc ffe6cc ffffcc e6ffcc ccffcc ccffff cce5ff ccccff e5ccff ffcce6 ff9999 ffcc99 ffff99 ccff99 99ff99 99ffff 99ccff 9999ff cc99ff ff99cc ff6666 ffb366 ffff66 b3ff66 66ff66 66ffff 66b2ff 6666ff b266ff ff66b3",
    };

    function seeds(box, pick, current) {
      if (typeof swatchPicker !== "function") return;
      for (const [name, list] of Object.entries(SEEDS)) {
        const colours = list.split(" ").map((c) => `#${c}`);
        const row = swatchPicker({ label: name, value: colours.includes(current) ? current : null, palette: Object.fromEntries(colours.map((c) => [c, c])), none: null, onChoose: pick });
        box.append(wbColourHeading(name), row);
      }
      //: The rows landed after the popover was placed: place it again by the shared helper, which caps it
      //: to the room beside its opener (the status bar's top, not the window's) and scrolls inside (L-mindmap-30).
      const menu = box.closest("#wb-colour-menu");
      if (menu && !menu.classList.contains("hidden") && menu._escapedOpener) placeEscapedMenu(menu, menu._escapedOpener);
    }

    return {
      parse: wbColourParse, fillIsOn: wbFillIsOn, fillToggle: wbFillTogglePatch, fillColour: wbFillColourPatch,
      setAlpha: wbFmtSetAlpha, opacity: wbColourOpacity, fields: wbColourFields, palettes: wbColourPalettes,
    };
  })();
  Object.assign(kit, { WB_COLOUR_SWATCHES, wbColour, wbColourButton, wbColourHeading, wbColourMenu, wbColourName, wbColourPairOf, wbColourState, wbHexOf, wbRecentColours, wbRememberColour, wbSetColourField, wbWellExpanded, wbWriteColourPair });
  Object.assign(window, { wbColourState, wbColourMenu, wbColourHeading, wbColour });
})();
