// whiteboard-format-colour-menu.js: the board's rows of the colour popover, the paper menu,
// the eyedropper and the colour wiring, out of whiteboard-format.js (L-world-class-914 size cap).
// Classic script, wrapped; loads right after whiteboard-format-colour.js, sharing the `window.WbFormatKit` kit.

(() => {
  const kit = window.WbFormatKit;
  const { wbColour, wbColourState } = kit;

  //: The popover, built for one field each time it opens (the pair's two
  //: colours change between opens).
  async function wbOpenColourMenu(input) {
    if (!(await ensureModule("colourPicker"))) {
      input.dataset.native = "1";
      try { input.showPicker(); } catch { /* no picker: the field stays as it is */ }
      return;
    }
    const menu = document.getElementById("wb-colour-menu");
    //: **A Fill or Border tab keeps the panel where it is** (the 22-10 bug doc,
    //: "it moved the popup panel"). The tabs reopen the menu on the other
    //: field, and placing it against that field moved it: 310px left from the
    //: rail's ink to the tool's fill, and to the top left when the other well
    //: had no box (wb1025-colourtabs.js). The 0.6.1 fallback only caught the
    //: second case. A press on some other well still places it there.
    const open = Boolean(menu) && !menu.classList.contains("hidden");
    const partner = open && wbColourState.input ? kit.wbColourPairOf(wbColourState.input) : null;
    const own = input.getBoundingClientRect();
    //: And a field with no box (hidden with its group) never anchors it: that
    //: is a panel at 0,0.
    const keepAt = open && ((partner && (partner.fillEl === input || partner.borderEl === input)) || !(own.width || own.height))
      ? menu.getBoundingClientRect() : null;
    wbStopEyedrop();
    const name = kit.wbColourName(input);
    const rows = [];
    const pair = kit.wbColourPairOf(input);
    if (pair) {
      //: Which of the two is being set, and the other one press away.
      const seg = document.createElement("div");
      seg.className = "tabs-line popup-kinds wb-colour-pair";
      seg.setAttribute("role", "tablist");
      seg.setAttribute("aria-label", "Which colour");
      for (const [el, words] of [[pair.fillEl, "Fill"], [pair.borderEl, "Border"]]) {
        const button = document.createElement("button");
        button.type = "button";
        button.setAttribute("role", "tab");
        button.setAttribute("aria-selected", String(el === input));
        button.tabIndex = el === input ? 0 : -1;
        button.title = `Set the ${words.toLowerCase()} colour (${el.value})`;
        const dot = document.createElement("span");
        dot.className = "wb-swatch-dot";
        dot.setAttribute("aria-hidden", "true");
        dot.style.setProperty("--swatch", el.value);
        const label = document.createElement("span");
        label.textContent = words;
        button.append(dot, label);
        button.addEventListener("click", () => {
          if (el !== input) wbOpenColourMenu(el);
        });
        seg.append(button);
      }
      seg.addEventListener("keydown", (e) => {
        if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return;
        e.preventDefault();
        wbOpenColourMenu(input === pair.fillEl ? pair.borderEl : pair.fillEl).then(() => document.querySelector('#wb-colour-menu [role="tab"][aria-selected="true"]')?.focus());
      });
      const onBox = pair.on ? document.getElementById(pair.on) : null;
      const fillOff = Boolean(onBox && !onBox.checked && !onBox.indeterminate);
      const isFill = input === pair.fillEl;
      const match = kit.wbColourButton("equals", isFill ? "Same as border" : "Same as fill",
        isFill ? "Make the fill the border's colour" : "Make the border the fill's colour", () => {
          closeActionMenus();
          kit.wbWriteColourPair(pair, isFill ? "fill-from-border" : "border-from-fill");
        });
      match.classList.add("wb-colour-match");
      if (!isFill && fillOff) {
        match.disabled = true;
        match.title = "No fill to match: pick a fill first"; match.setAttribute("aria-description", "The shape has no fill to match: pick a fill first");
      }
      const swap = kit.wbColourButton("arrows-left-right", "Swap", "Swap the fill and border colours", () => {
        closeActionMenus();
        kit.wbWriteColourPair(pair, "swap");
      });
      swap.classList.add("wb-colour-swap");
      if (pair.selection && fillOff) {
        swap.disabled = true;
        swap.title = "No fill to swap: pick a fill first"; swap.setAttribute("aria-description", "The shape has no fill to swap: pick a fill first");
      }
      const actions = document.createElement("div");
      actions.className = "colour-actions";
      actions.append(match, swap);
      rows.push(seg, actions);
    }
    const opacityRow = wbColour.opacity(input);
    const dropper = kit.wbColourButton("eyedropper", "Pick from the board",
      "Take a colour from a shape, a line, a text box or any colour button: Alt takes a shape's border", () => {
        if (wbColourState.eyedrop) wbStopEyedrop();
        else wbStartEyedrop();
      });
    dropper.id = "wb-colour-eyedrop";
    dropper.setAttribute("aria-pressed", "false");
    //: What a press on a shape takes, said rather than only held under Alt
    //: (a touch screen has no Alt); shown while the eyedropper is on.
    const take = document.createElement("label");
    take.className = "wb-snap-label wb-colour-take hidden";
    take.id = "wb-colour-take";
    take.title = "Take the border colour, not the fill"; take.setAttribute("aria-description", "Take a shape's border colour rather than its fill (Alt does the same)");
    const takeBox = document.createElement("input");
    takeBox.type = "checkbox";
    takeBox.checked = wbColourState.takeBorder;
    takeBox.addEventListener("change", () => {
      wbColourState.takeBorder = takeBox.checked;
    });
    const takeWords = document.createElement("span");
    takeWords.textContent = "Take a shape's border";
    take.append(takeBox, takeWords);
    wbColourState.input = input;
    wbColourState.handle = await ColourPicker.forField(input, {
      plain: true,
      id: "wb-colour-menu",
      className: "wb-colour-menu",
      name,
      title: input.classList.contains("wb-mixed") ? `${name}: mixed, a pick sets them all` : name,
      keepAt,
      extras: {
        top: rows,
        palettes: typeof wbLibState !== "undefined" ? wbColour.palettes : null,
        tools: [dropper],
        bottom: [take, opacityRow],
      },
      onAlpha: (alpha) => opacityRow?.setValue(Math.round(alpha * 100)),
      onEscape: () => {
        if (!wbColourState.eyedrop) return false;
        wbStopEyedrop();
        return true;
      },
      //: Closed by anything (a pick, outside, Escape, another menu): the eyedropper goes with it.
      onClose: () => {
        wbStopEyedrop();
        for (const el of document.querySelectorAll(".wb-colour-target")) {
          el.classList.remove("wb-colour-target");
          kit.wbWellExpanded(el, false);
        }
      },
    });
    kit.wbWellExpanded(input, true);
    input.classList.add("wb-colour-target");
  }

  //: A sticky note's paper in the same popover as the colour wells (INBOX 1300
  //: C18): the seven papers, the current one checked, then any colour.
  async function wbOpenPaperMenu(button) {
    if (!(await ensureModule("colourPicker"))) return;
    wbStopEyedrop();
    wbColourState.input = null;
    const now = (button.dataset.paper || "").toLowerCase();
    wbColourState.handle = await ColourPicker.open(button, {
      id: "wb-colour-menu",
      className: "wb-colour-menu",
      title: "Note colour",
      value: now,
      palette: Object.fromEntries(WB_STICKY_PAPERS.map((p) => [p.label.toLowerCase(), p.value])),
      onChange: (colour) => wbSetStickyPaper(colour),
      judge: { kind: "words", on: "#1f2430", mode: "both" },
    });
    button.classList.add("wb-colour-target");
  }

  //: **The eyedropper** (the owner: "I tried to click the colour circle on the
  //: fill colour circle in the tools popup above the shape but it just opened
  //: that colour picker menu instead of getting the colour"). While it is on,
  //: the next press anywhere takes a colour instead of doing what it would:
  //: a colour button gives its colour, a shape its fill (its border with Alt),
  //: a line its ink, a text box its fill or, with Alt, its edge. The press
  //: never reaches what is under it. A press on nothing with a colour, or
  //: Escape, puts it away.
  //: The crosshair goes on what the pointer is over, not on the page: as `html.wb-eyedropping *` it restyled every element there is
  //: (2,374 on a board of 40 notes, 160ms of the press and 149 of the way out at 4x CPU; the owner's log, 2026-12-22).
  function wbEyedropCursor(e) {
    document.querySelector(".wb-eyedropping")?.classList.remove("wb-eyedropping");
    if (wbColourState.eyedrop) e?.target.classList.add("wb-eyedropping");
  }

  function wbStartEyedrop() {
    const menu = document.getElementById("wb-colour-menu");
    if (!menu || !wbColourState.input) return;
    wbColourState.eyedrop = true;
    const button = document.getElementById("wb-colour-eyedrop");
    window.addEventListener("pointerover", wbEyedropCursor, true);
    wbEyedropCursor({ target: button || menu });
    button?.setAttribute("aria-pressed", "true");
    document.getElementById("wb-colour-take")?.classList.remove("hidden");
    //: The "Take a shape's border" row made the box taller: place it again so its foot stays in the window.
    ColourPicker.place();
    wbColourState.handle?.title(`${kit.wbColourName(wbColourState.input)}: click a shape or a colour`);
    wbAnnounce(`Picking a colour for the ${kit.wbColourName(wbColourState.input).toLowerCase()}. Click a shape or a colour button; Alt takes a border. Escape stops.`);
  }

  function wbStopEyedrop() {
    if (!wbColourState.eyedrop) return;
    wbColourState.eyedrop = false;
    window.removeEventListener("pointerover", wbEyedropCursor, true);
    wbEyedropCursor();
    document.getElementById("wb-colour-eyedrop")?.setAttribute("aria-pressed", "false");
    document.getElementById("wb-colour-take")?.classList.add("hidden");
    if (wbColourState.input) wbColourState.handle?.title(kit.wbColourName(wbColourState.input));
  }

  //: The colour a press would take, or null.
  function wbSampleColour(target, border) {
    if (!(target instanceof Element)) return null;
    const field = target.closest('input[type="color"]');
    if (field) return kit.wbHexOf(field.value);
    const swatch = target.closest(".swatch-picker [role='radio'], .wb-paper-trigger, .wb-swatch-dot");
    if (swatch) {
      const style = getComputedStyle(swatch);
      return kit.wbHexOf(style.getPropertyValue("--swatch") || swatch.dataset.paper || style.backgroundColor);
    }
    const sketchEl = target.closest(".sketch-group[data-id]");
    if (sketchEl) {
      const sketch = wbFindItem("sketch", Number(sketchEl.dataset.id));
      const parsed = sketch ? wbSketchParsedData(sketch) || JSON.parse(sketch.data || "{}") : null;
      if (parsed) return kit.wbHexOf(border || !parsed.fill ? parsed.color : parsed.fill);
    }
    const objectEl = target.closest(".wb-object[data-id]");
    if (objectEl) {
      const object = wbFindItem("object", Number(objectEl.dataset.id));
      const d = object?.data || {};
      const picked = border ? d.border_color : (d.bg && d.bg !== "transparent" ? d.bg : d.color);
      const hex = kit.wbHexOf(picked);
      if (hex) return hex;
      const style = getComputedStyle(objectEl);
      return kit.wbHexOf(border ? style.borderTopColor : style.backgroundColor) || kit.wbHexOf(style.color);
    }
    const card = target.closest(".node-card");
    if (card) return kit.wbHexOf(getComputedStyle(card)[border ? "borderTopColor" : "backgroundColor"]);
    return null;
  }

  window.addEventListener("pointerdown", (e) => {
    if (!wbColourState.eyedrop) return;
    const menu = document.getElementById("wb-colour-menu");
    if (!menu || menu.classList.contains("hidden")) {
      wbStopEyedrop();
      return;
    }
    if (menu.contains(e.target)) return;
    const colour = wbSampleColour(e.target, e.altKey || wbColourState.takeBorder);
    if (!colour) {
      wbStopEyedrop();
      return;
    }
    e.preventDefault();
    e.stopImmediatePropagation();
    wbColourState.swallowClick = true;
    const input = wbColourState.input;
    wbStopEyedrop();
    wbAnnounce(`${kit.wbColourName(input)} ${colour}.`);
    kit.wbSetColourField(input, colour);
    closeActionMenus();
  }, true);

  //: The click that follows a taken press is the press's: it must not open
  //: the menu of the colour button it was taken from.
  window.addEventListener("click", (e) => {
    if (!wbColourState.swallowClick) return;
    wbColourState.swallowClick = false;
    e.preventDefault();
    e.stopImmediatePropagation();
  }, true);

  window.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && wbColourState.eyedrop) {
      e.preventDefault();
      e.stopImmediatePropagation();
      wbStopEyedrop();
    }
  }, true);

  //: A board colour field opens the popover with the board's rows (the one listener at boot asks `colourOpener`); a
  //: colour set any way at all (the popover, the eyedropper) joins the recent row. The fields are in the board
  //: template, so they are wired when it is stamped.
  onSurface("board", () => {
    for (const input of document.querySelectorAll('input[type="color"].wb-color-picker')) input.colourOpener ||= () => wbOpenColourMenu(input);
  });
  onDomReady(() => {
    document.addEventListener("change", (e) => {
      if (e.target instanceof HTMLInputElement && e.target.matches('input[type="color"].wb-color-picker')) window.ColourPicker?.remember(e.target.value);
    }, true);
  });
  Object.assign(kit, { wbStopEyedrop });
  Object.assign(window, { wbOpenPaperMenu, wbStopEyedrop });
})();
