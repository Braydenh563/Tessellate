// whiteboard-format-colour-menu.js: the colour and paper menus, the eyedropper and the colour wiring, out of whiteboard-format.js (L-world-class-914 size cap).
// Classic script, wrapped; loads right after whiteboard-format-colour.js, sharing the `window.WbFormatKit` kit.

(() => {
  const kit = window.WbFormatKit;
  const { WB_COLOUR_SWATCHES, wbColour, wbColourHeading, wbColourMenu, wbColourState } = kit;

  //: The popover, built for one field each time it opens (the recent row and
  //: the pair's two colours change between opens).
  async function wbOpenColourMenu(input) {
    if (typeof swatchPicker !== "function" && !(await ensureModule("categories"))) {
      try { input.showPicker(); } catch { /* no picker: the field stays as it is */ }
      return;
    }
    const menu = wbColourMenu();
    //: **A Fill or Border tab keeps the panel where it is** (the 22-10 bug doc,
    //: "it moved the popup panel"). The tabs reopen the menu on the other
    //: field, and placing it against that field moved it: 310px left from the
    //: rail's ink to the tool's fill, and to the top left when the other well
    //: had no box (wb1025-colourtabs.js). The 0.6.1 fallback only caught the
    //: second case. A press on some other well still places it there.
    const open = !menu.classList.contains("hidden");
    const partner = open && wbColourState.input ? kit.wbColourPairOf(wbColourState.input) : null;
    const own = input.getBoundingClientRect();
    //: And a field with no box (hidden with its group) never anchors it: that
    //: is a panel at 0,0.
    const keepAt = open && ((partner && (partner.fillEl === input || partner.borderEl === input)) || !(own.width || own.height))
      ? menu.getBoundingClientRect() : null;
    wbStopEyedrop();
    wbColourState.input = input;
    const name = kit.wbColourName(input);
    menu.setAttribute("aria-label", name);
    const pick = (colour) => {
      kit.wbSetColourField(input, colour);
      closeActionMenus();
    };
    const head = document.createElement("p");
    head.className = "wb-colour-head";
    head.id = "wb-colour-head";
    head.textContent = input.classList.contains("wb-mixed") ? `${name}: mixed, a pick sets them all` : name;
    const rows = [head];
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
      actions.className = "wb-colour-actions";
      actions.append(match, swap);
      rows.push(seg, actions);
    }
    const current = kit.wbHexOf(input.value);
    const recent = kit.wbRecentColours();
    rows.push(wbColourHeading("Recent"));
    if (recent.length) {
      const row = swatchPicker({ label: "Recent colours", value: current, palette: Object.fromEntries(recent.map((c) => [c, c])), none: null, onChoose: pick });
      row.classList.add("wb-colour-recent");
      rows.push(row);
    } else {
      const empty = document.createElement("p");
      empty.className = "muted empty-line wb-colour-recent-empty";
      empty.textContent = "Colours you pick show here.";
      rows.push(empty);
    }
    rows.push(wbColourHeading("Colours"));
    const byHex = Object.fromEntries(Object.entries(WB_COLOUR_SWATCHES).map(([k, v]) => [v, k]));
    const board = swatchPicker({ label: "Board colours", value: byHex[current] || null, palette: WB_COLOUR_SWATCHES, none: null, onChoose: (key) => pick(WB_COLOUR_SWATCHES[key]) });
    rows.push(board);
    if (typeof wbLibState !== "undefined") rows.push(wbColour.palettes(pick, current));
    let opacityRow = null;
    const custom = wbColour.fields(input, (alpha) => opacityRow?.setValue(Math.round(alpha * 100)));
    opacityRow = wbColour.opacity(input);
    rows.push(wbColourHeading("Custom"), custom);
    if (opacityRow) rows.push(opacityRow);
    const tools = document.createElement("div");
    tools.className = "wb-colour-actions";
    const dropper = kit.wbColourButton("eyedropper", "Pick from the board",
      "Take a colour from a shape, a line, a text box or any colour button: Alt takes a shape's border", () => {
        if (wbColourState.eyedrop) wbStopEyedrop();
        else wbStartEyedrop();
      });
    dropper.id = "wb-colour-eyedrop";
    dropper.setAttribute("aria-pressed", "false");
    //: The browser's own eyedropper reads any pixel on the screen; where it
    //: does not exist the board one above is all there is.
    const screen = "EyeDropper" in window ? kit.wbColourButton("eyedropper", "From screen", "Take any colour on the screen", async () => {
      try {
        const picked = await new window.EyeDropper().open();
        custom.commit(picked.sRGBHex);
      } catch {
        /* cancelled with Escape: nothing to take */
      }
    }) : null;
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
    tools.append(dropper);
    if (screen) tools.append(screen);
    rows.push(tools, take);
    menu.replaceChildren(...rows);
    closeActionMenus();
    window._menuOpenedAt = performance.now();
    menu._escapedOpener = input;
    menu.classList.add("action-menu-escaped");
    menu.classList.remove("hidden");
    kit.wbWellExpanded(input, true);
    input.classList.add("wb-colour-target");
    if (keepAt) {
      //: The same corner, pulled back inside the window if the other field's
      //: rows made the panel taller.
      const box = menu.getBoundingClientRect();
      menu.style.left = `${Math.round(Math.max(8, Math.min(keepAt.left, window.innerWidth - 8 - box.width)))}px`;
      menu.style.top = `${Math.round(Math.max(8, Math.min(keepAt.top, window.innerHeight - 8 - box.height)))}px`;
    } else {
      placeEscapedMenu(menu, input);
    }
    (menu.querySelector('[role="radio"][tabindex="0"]') || menu.querySelector("button"))?.focus({ preventScroll: true });
  }

  //: A sticky note's paper in the same popover as the colour wells (INBOX 1300
  //: C18): one row of the seven papers, the current one checked, arrow keys
  //: moving along it, Escape closing and returning focus to the button.
  async function wbOpenPaperMenu(button) {
    if (typeof swatchPicker !== "function" && !(await ensureModule("categories"))) return;
    const menu = wbColourMenu();
    wbStopEyedrop();
    wbColourState.input = null;
    menu.setAttribute("aria-label", "Note colour");
    const head = document.createElement("p");
    head.className = "wb-colour-head";
    head.textContent = "Note colour";
    const byKey = Object.fromEntries(WB_STICKY_PAPERS.map((p) => [p.label.toLowerCase(), p.value]));
    const now = (button.dataset.paper || "").toLowerCase();
    const row = swatchPicker({
      label: "Note colours",
      value: Object.keys(byKey).find((k) => byKey[k] === now) || null,
      palette: byKey,
      none: null,
      onChoose: (key) => {
        closeActionMenus();
        wbSetStickyPaper(byKey[key]);
        button.focus({ preventScroll: true });
      },
    });
    menu.replaceChildren(head, row);
    closeActionMenus();
    window._menuOpenedAt = performance.now();
    menu._escapedOpener = button;
    menu.classList.add("action-menu-escaped");
    menu.classList.remove("hidden");
    button.setAttribute("aria-expanded", "true");
    button.classList.add("wb-colour-target");
    placeEscapedMenu(menu, button);
    (menu.querySelector('[role="radio"][tabindex="0"]') || menu.querySelector("button"))?.focus({ preventScroll: true });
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
    const menu = wbColourState.menu;
    if (!menu || !wbColourState.input) return;
    wbColourState.eyedrop = true;
    const button = document.getElementById("wb-colour-eyedrop");
    window.addEventListener("pointerover", wbEyedropCursor, true);
    wbEyedropCursor({ target: button || menu });
    button?.setAttribute("aria-pressed", "true");
    document.getElementById("wb-colour-take")?.classList.remove("hidden");
    //: The "Take a shape's border" row made the box taller: place it again so its foot stays in the window.
    if (menu._escapedOpener) placeEscapedMenu(menu, menu._escapedOpener);
    const head = document.getElementById("wb-colour-head");
    if (head) head.textContent = `${kit.wbColourName(wbColourState.input)}: click a shape or a colour`;
    wbAnnounce(`Picking a colour for the ${kit.wbColourName(wbColourState.input).toLowerCase()}. Click a shape or a colour button; Alt takes a border. Escape stops.`);
  }

  function wbStopEyedrop() {
    if (!wbColourState.eyedrop) return;
    wbColourState.eyedrop = false;
    window.removeEventListener("pointerover", wbEyedropCursor, true);
    wbEyedropCursor();
    document.getElementById("wb-colour-eyedrop")?.setAttribute("aria-pressed", "false");
    document.getElementById("wb-colour-take")?.classList.add("hidden");
    const head = document.getElementById("wb-colour-head");
    if (head && wbColourState.input) head.textContent = kit.wbColourName(wbColourState.input);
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
    const menu = wbColourState.menu;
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

  //: Every board colour field opens the popover; a colour set any way at all
  //: (the popover, the browser's dialog, the eyedropper) joins the recent row.
  //: The fields are in the board template, so they are wired when it is stamped.
  onSurface("board", () => {
    for (const input of document.querySelectorAll('input[type="color"].wb-color-picker')) {
      if (input.dataset.wbColourWell) continue;
      input.dataset.wbColourWell = "1";
      input.addEventListener("click", (e) => {
        if (wbColourState.eyedrop) return;
        e.preventDefault();
        wbOpenColourMenu(input);
      });
    }
  });
  onDomReady(() => {
    document.addEventListener("change", (e) => {
      if (e.target instanceof HTMLInputElement && e.target.matches('input[type="color"].wb-color-picker')) kit.wbRememberColour(e.target.value);
    }, true);
  });
  Object.assign(kit, { wbStopEyedrop });
  Object.assign(window, { wbOpenPaperMenu, wbStopEyedrop });
})();
