(() => {
  // whiteboard-present.js: presenting a board's frames: the slide walk, the laser pointer and the bar (decision 16).
  // Moved out of whiteboard.js whole (L286) and wrapped: only what other files call goes on `window`; nothing here runs at load.
  //: --- Presenting a board's frames (WHITEBOARD_PLAN decision 16) -------------
  //:
  //: tldraw's and Miro's shape: the frames are the slides. View, Present frames fills the window with the board,
  //: hides every control but one small bar, and shows the frames one at a time in reading order (rows from the top,
  //: left to right in a row: the Tab walk's order), each zoomed to fill the screen with its title. The arrow keys,
  //: Space, Page Up and Page Down, Home and End walk; Escape or the bar's X ends it and puts the board back as it
  //: was. It is a view: no key edits the board while it runs. A board with no frame says how to make one rather than
  //: presenting nothing.

  //: Rows first: two frames whose tops are closer than half the shorter one's
  //: height sit in one row, read left to right; rows are read top to bottom.
  function wbFramesInOrder() {
    const frames = (wbState.objects || []).filter((o) => o.kind === "frame").sort((a, b) => a.y - b.y);
    const rows = [];
    for (const frame of frames) {
      const row = rows[rows.length - 1];
      if (row && Math.abs(frame.y - row[0].y) < Math.min(frame.height, row[0].height) / 2) row.push(frame);
      else rows.push([frame]);
    }
    const reading = rows.flatMap((row) => row.sort((a, b) => a.x - b.x));
    //: **A page number wins** (decision 22): the sidebar's Pages tab writes
    //: `page` on every frame when it reorders them; a frame without one (made
    //: since) follows the numbered ones in reading order.
    if (!reading.some((f) => Number.isFinite(f.data?.page))) return reading;
    const at = new Map(reading.map((f, i) => [f, i]));
    const page = (f) => (Number.isFinite(f.data?.page) ? f.data.page : Infinity);
    return reading.slice().sort((a, b) => page(a) - page(b) || at.get(a) - at.get(b));
  }

  //: The steps: a board's frames, or a map's branches (MINDMAP_PLAN decision
  //: 21). Each step answers its box live (a title's strip included), so a
  //: frame deleted or a branch folded mid-run is followed, not remembered. No frames: the whole board is one slide (L-whiteboard-1579).
  function wbPresentSteps() {
    if (!wbIsMap()) {
      if (!wbFramesInOrder().length && wbContentBounds()) return [{ frameId: null, title: () => "Whole board", box: () => { const b = wbContentBounds(); return b && { x: b.minX, y: b.minY, w: b.width, h: b.height }; } }];
      return wbFramesInOrder().map((f) => {
        const frame = () => (wbState.objects || []).find((o) => o.id === f.id);
        return {
          frameId: f.id, title: () => wbFrameTitle(frame()),
          box: () => {
            const now = frame();
            return now ? wbStartPresenting.slide(now) : null;
          },
        };
      });
    }
    if (wbMapBuild.on) return wbMapBuild.steps;
    return wbStudy.on ? wbMapStudySteps() : wbMapPresentSteps();
  }

  function wbStartPresenting({ from = "selection" } = {}) {
    const steps = wbPresentSteps();
    if (!steps.length) {
      //: Insert, Frame names the way on a phone too (L-ui-modernisation-1369).
      toast(wbIsMap() ? "This map has no topics to present." : "Add a frame first (Insert, Frame, or F): each frame is one step of the presentation.");
      return;
    }
    const host = document.getElementById("library-view-whiteboard");
    const container = wbInstances.container();
    if (!host || !container) return;
    const startAt = from === "start" ? 0 : wbPresentStartIndex(steps);
    clearWbSelection();
    wbPresent = {
      steps,
      at: startAt,
      wasFull: host.classList.contains("wb-fullscreen"),
      camera: d3.zoomTransform(container), fitted: wbFit.on,
      focus: document.activeElement,
      //: The tool's cursor is inline (`updateWbCursor`), which no sheet rule passes; lifted while presenting, put back after.
      cursor: container.style.cursor,
    };
    container.style.cursor = "";
    toggleWhiteboardFullscreen(true);
    wbPresentLaserButton();
    host.classList.add("wb-presenting");
    wbPresentAlone(host);
    wbFmtState.hints?.dropToolHints();
    wbStartPresenting.notes.start();
    const folded = wbPresentFolded();
    wbPresentApplyFold(folded);
    host.addEventListener("pointermove", wbPresentCursorWake);
    wbPresentCursorWake();
    //: After the chrome has gone, so the frame is fitted to the room it has.
    requestAnimationFrame(() => {
      wbPresentShow(startAt);
      //: On one frame Next has nowhere to go and cannot take the focus, which then stayed on the page behind.
      const next = document.getElementById("wb-present-next");
      document.getElementById(folded ? "wb-present-handle" : next?.disabled ? "wb-present-end" : "wb-present-next")?.focus({ preventScroll: true });
    });
  }

  //: The page behind the slide takes no focus while presenting: Tab from the bar walked the app's hidden tabs and
  //: buttons. Everything beside the board, all the way up, but what speaks (a toast, a live region) or is a menu.
  function wbPresentAlone(host) {
    wbPresent.asleep = [];
    for (let at = host; at && at !== document.body; at = at.parentElement) {
      for (const el of at.parentElement.children) {
        if (el === at || el.inert || el.matches("script, style, template, [aria-live], [role=status], .action-menu") || el.querySelector("[aria-live]")) continue;
        el.inert = true;
        wbPresent.asleep.push(el);
      }
    }
  }

  //: **The cursor and the bar while presenting** (the owner, 2026-11-22). Over the slide the cursor is
  //: the plain arrow, never an item's hover cursor, and it hides once the mouse rests, back on the next
  //: move, the way a slideshow does; over the bar it is always the normal cursor (the bar is outside the
  //: canvas, so the rule never reaches it). H or the bar's caret folds the bar to a small handle that
  //: brings it back; the choice is kept in this browser.
  const WB_PRESENT_FOLD_KEY = "wb-present-bar-folded";
  const WB_PRESENT_CURSOR_REST_MS = 1500;

  function wbPresentCursorWake() {
    const host = document.getElementById("library-view-whiteboard");
    if (!host) return;
    host.classList.remove("wb-cursor-rest");
    clearTimeout(wbPresentCursorWake.timer);
    if (!wbPresent) return;
    wbPresentCursorWake.timer = setTimeout(() => {
      if (wbPresent) host.classList.add("wb-cursor-rest");
    }, WB_PRESENT_CURSOR_REST_MS);
  }

  function wbPresentFolded() {
    return prefs.get(WB_PRESENT_FOLD_KEY, "0") === "1";
  }

  function wbPresentApplyFold(folded) {
    document.getElementById("wb-present-bar")?.classList.toggle("hidden", folded);
    document.getElementById("wb-present-handle")?.classList.toggle("hidden", !folded);
  }

  function wbPresentFold(folded = !wbPresentFolded()) {
    prefs.set(WB_PRESENT_FOLD_KEY, folded ? "1" : "0");
    wbPresentApplyFold(folded);
    //: The frame takes the room the bar gave back, or gives it up again.
    if (wbPresent) wbPresentShow(wbPresent.at);
    const moveFocus = document.activeElement?.closest?.("#wb-present-bar, #wb-present-handle");
    if (moveFocus) document.getElementById(folded ? "wb-present-handle" : "wb-present-fold")?.focus({ preventScroll: true });
  }

  function wbPresentShow(index) {
    if (!wbPresent) return;
    const steps = wbPresent.steps.filter((step) => step.box());
    if (!steps.length) {
      wbStopPresenting();
      return;
    }
    wbPresent.steps = steps;
    const at = Math.max(0, Math.min(steps.length - 1, index));
    wbPresent.at = at;
    //: The slide moves under the ring: it goes until the pointer or Tab lands again.
    wbPresent.ringAt = null;
    wbPresentRingAt(null);
    //: A mode's own part of the step (Build up shows its topics) before the caption and the fit.
    steps[at].enter?.();
    const held = document.activeElement;
    wbPresentCaption(at, steps);
    wbPresentSteady(held, at, steps);
    wbStartPresenting.notes.sync(at, steps);
    //: **The page number, typeable** (INBOX 1694 b, value-field.js): a small field before the page picker, "2" then
    //: "of 5 · Title". Type a number and Enter to go there; Escape puts it back. Built on a presentation's first step,
    //: removed with it; the picker beside it is the list of every page with its title.
    if (!wbPresent.pageField) {
      const slot = document.getElementById("wb-present-count");
      const host = document.createElement("span");
      host.className = "wb-present-page";
      slot?.prepend(host);
      wbPresent.pageField = valueField(host, {
        value: at + 1,
        min: 1,
        max: () => wbPresent?.steps.length || 1,
        label: "Page number",
        onCommit: (n) => wbPresentShow(n - 1),
      });
    }
    wbPresent.pageField.set(at + 1);
    const box = steps[at].box();
    wbStartPresenting.stage(steps[at].frameId == null ? null : box);
    const container = wbInstances.container();
    const rect = container.getBoundingClientRect();
    const side = wbStartPresenting.notes.room(rect.width); // the presenter panel's strip
    const pad = Math.min(48, rect.width * 0.05);
    //: And the bar keeps its own strip at the foot, so it never sits on the frame.
    const bar = document.getElementById("wb-present-bar");
    const foot = bar ? bar.offsetHeight + 16 : 0;
    const w = Math.max(1, box.w), h = Math.max(1, box.h);
    const room = rect.height - pad * 2 - foot;
    const k = Math.max(0.1, Math.min(4, (rect.width - side - pad * 2) / w, room / h));
    const cx = box.x + w / 2, cy = box.y + h / 2;
    const target = d3.zoomIdentity.translate((rect.width - side) / 2 - k * cx, pad + room / 2 - k * cy).scale(k);
    if (k < WB_BOARD_PHONE_MIN_SCALE && rect.width <= WB_MAP_PHONE_MAX_WIDTH && rect.height > rect.width && !wbPresent.turnHint) toast("Turn your phone sideways to read this slide."), (wbPresent.turnHint = true);
    const reduce = reducedMotionWanted();
    const sel = d3.select(container);
    (reduce ? sel : sel.transition().duration(320)).call(wbZoom.transform, target);
  }

  //: The bar's caption for a step, set before the frame is fitted because a
  //: caption that wraps makes the bar taller and the frame keeps clear of it.
  //: The caption is the page picker (INBOX 1425): one `kebabMenu` whose opener shows "N of M: title" centred with a
  //: caret and whose rows are every step, so a click jumps to any page. The menu is built once per presentation and
  //: its rows are refreshed here, so the opener (and the focus on it) survives a step. A caption the bar's width
  //: would cut (a study question on a phone, a study note's answer) takes a line of its own above the buttons
  //: instead, whole on hover as well.
  function wbPresentCaption(at, steps) {
    const slot = document.getElementById("wb-present-count");
    const bar = document.getElementById("wb-present-bar");
    const prev = document.getElementById("wb-present-prev");
    const next = document.getElementById("wb-present-next");
    if (prev) prev.disabled = at === 0;
    if (next) next.disabled = at === steps.length - 1;
    if (wbStudy.on) wbMapStudySyncBar();
    if (!slot) return;
    //: The page number is the bar's typeable field (`wbPresentPageField`); the opener says the rest.
    const caption = `of ${steps.length} \u00b7 ${steps[at].title()}`;
    const items = steps.map((step, i) => ({
      label: `${i + 1}. ${step.title()}`,
      run: () => wbPresentShow(i),
    }));
    const fresh = kebabMenu(items, "Go to a page");
    let wrap = slot.querySelector(":scope > .menu-wrap");
    if (!wrap) {
      wrap = fresh;
      const first = wrap.querySelector(":scope > button");
      first.id = "wb-present-pick";
      first.classList.remove("icon-only", "kebab-opener");
      first.classList.add("wb-present-pick");
      first.replaceChildren();
      const label = document.createElement("span");
      label.className = "wb-present-pick-title";
      const caret = document.createElement("i");
      caret.className = "ph ph-caret-up wb-present-pick-caret";
      caret.setAttribute("aria-hidden", "true");
      first.append(label, caret);
      //: Opened, the menu lands on the current page rather than the first.
      first.addEventListener("click", () => {
        const row = document.querySelector(".action-menu:not(.hidden) .menu-item[aria-current]");
        row?.focus({ preventScroll: true });
        row?.scrollIntoView({ block: "nearest" });
      });
      //: Kept, as the laser menu's is: an open menu is parked on the body, and
      //: a row's `run` steps the page (and lands here) before it is back, so a
      //: lookup through the wrap finds nothing and the rows stay the old page's.
      wrap.pickMenu = wrap.querySelector(".action-menu");
      slot.replaceChildren(wrap);
    } else {
      wrap.pickMenu.replaceChildren(...fresh.querySelector(".action-menu").children);
    }
    const opener = wrap.querySelector(":scope > button");
    const words = opener.querySelector(".wb-present-pick-title");
    opener.title = words.textContent = caption;
    opener.setAttribute("aria-label", `Page ${at + 1} of ${steps.length}, ${steps[at].title()}. Go to a page`);
    wbAnnounce(`Page ${at + 1} of ${steps.length}, ${steps[at].title()}`); //: said once; the slot also holds the page list, which a live region read out whole (L-whiteboard-2132)
    const rows = [...wrap.pickMenu.querySelectorAll(".menu-item")];
    if (rows[at]) {
      rows[at].setAttribute("aria-current", "step");
      rows[at].classList.add("wb-present-pick-row");
      const mark = document.createElement("i");
      mark.className = "ph ph-check wb-present-pick-check";
      mark.setAttribute("aria-hidden", "true");
      rows[at].append(mark);
    }
    //: A board's frame title keeps the cell's fixed width and ellipsis, so the
    //: arrows sit at the same x on every page (INBOX K32); only a study note
    //: (long question or answer) takes a line of its own.
    slot.classList.remove("is-wide");
    if (bar) bar.style.flexWrap = "";
    if (!bar || !wbStudy.on || words.scrollWidth <= words.clientWidth) return;
    slot.classList.add("is-wide");
    bar.style.flexWrap = "wrap";
  }

  //: **A laser pointer while presenting** (canvasdepth; Excalidraw's and
  //: tldraw's): L or the bar's button; the pointer leaves a short trail that
  //: fades by CSS (`wb-laser-fade`), so no frame loop runs for it, and it draws nothing on the board. Beside the
  //: button a small `kebabMenu` sets how it looks (INBOX 1577): the trail on or off, the ring's pulse on or off
  //: (1628), a look (dot, trail, ring, spotlight) and a colour from the board's palette (`prefs`, key `wb-laser`), under the outline's own switch. The looks animate with transform and opacity only,
  //: and under reduced motion the trail is off whatever was chosen.
  const wbLaser = {
    looks: { dot: "Dot", trail: "Trail", ring: "Ring", spotlight: "Spotlight" },
    prefs() {
      const saved = prefs.json("wb-laser", {});
      return {
        trail: saved.trail !== false,
        //: The ring's pulse, a switch like the trail (the owner, 2026-11-04, INBOX 1628).
        pulse: saved.pulse !== false,
        look: Object.hasOwn(wbLaser.looks, saved.look) ? saved.look : "trail",
        colour: Object.hasOwn(WB_RUN_SWATCHES, saved.colour) || hexRgb.six(saved.colour) ? saved.colour : "red",
      };
    },
    set(change) {
      prefs.setJSON("wb-laser", { ...wbLaser.prefs(), ...change });
      wbLaser.apply();
      wbLaser.menu();
    },
    //: The layer wears the look and the colour as a data attribute and a custom
    //: property, so a change repaints the head and the tail without rebuilding.
    apply() {
      const layer = document.getElementById("wb-laser-layer");
      if (!layer) return;
      const { look, colour, pulse } = wbLaser.prefs();
      layer.dataset.look = look;
      layer.dataset.pulse = pulse ? "on" : "off";
      layer.style.setProperty("--wb-laser", colour === "red" ? "var(--error)" : WB_RUN_SWATCHES[colour] || readableTone.both(colour));
    },
    //: A colour of one's own, tried on the pointer while choosing and kept once when the picker shuts.
    async own() {
      if (!(await ensureModule("colourPicker"))) return;
      const was = wbLaser.prefs().colour;
      const opening = WB_RUN_SWATCHES[was] || was;
      let picked = opening;
      ColourPicker.open(document.getElementById("wb-present-laser-opener"), {
        title: "Laser colour",
        value: opening,
        judge: { kind: "mark", mode: "both" },
        onInput: (hex) => document.getElementById("wb-laser-layer")?.style.setProperty("--wb-laser", readableTone.both(hex)),
        onChange: (hex) => (picked = hex),
        onClose: () => (picked !== opening ? wbLaser.set({ colour: picked }) : wbLaser.apply()),
      });
    },
    //: Rows are rebuilt on each change so the chosen ones carry a check, the way
    //: the page picker marks its current page.
    menu() {
      const button = document.getElementById("wb-present-laser");
      if (!button) return;
      const now = wbLaser.prefs();
      const items = [
        { label: `Outline what I point at: ${wbPresentRingOn() ? "on" : "off"}`, keys: "O", group: "ring", run: () => wbPresentRingToggle() },
        { heading: "Laser pointer", group: "trail" },
        { label: now.trail ? "Trail: on" : "Trail: off", group: "trail", run: () => wbLaser.set({ trail: !now.trail }) },
        //: Only the ring pulses, so the row shows while the ring is the look.
        ...(now.look === "ring" ? [{ label: now.pulse ? "Pulse: on" : "Pulse: off", group: "trail", run: () => wbLaser.set({ pulse: !now.pulse }) }] : []),
        ...Object.entries(wbLaser.looks).map(([key, name]) => ({ label: name, group: "look", run: () => wbLaser.set({ look: key }) })),
        {
          label: "Colour",
          group: "colour",
          items: [...Object.keys(WB_RUN_SWATCHES).map((key) => ({
            label: key[0].toUpperCase() + key.slice(1),
            run: () => wbLaser.set({ colour: key }),
          })), { label: "More colours", run: () => wbLaser.own() }],
        },
      ];
      const fresh = kebabMenu(items, "Presentation options");
      let wrap = document.getElementById("wb-present-laser-menu");
      if (!wrap) {
        wrap = fresh;
        wrap.id = "wb-present-laser-menu";
        wrap.querySelector(":scope > button").id = "wb-present-laser-opener";
        //: Kept, because an open menu is moved to the body and a row's `run`
        //: fires before it is back, so a lookup through the wrap finds nothing.
        wrap.laserMenu = wrap.querySelector(".action-menu");
        button.after(wrap);
      } else {
        wrap.laserMenu.replaceChildren(...fresh.querySelector(".action-menu").children);
      }
      const chosen = new Set([wbLaser.looks[now.look], WB_RUN_SWATCHES[now.colour] ? now.colour[0].toUpperCase() + now.colour.slice(1) : "More colours"]);
      for (const row of wrap.laserMenu.querySelectorAll(".menu-item")) {
        if (!chosen.has(row.textContent.trim())) continue;
        row.setAttribute("aria-current", "true");
        const mark = document.createElement("i");
        mark.className = "ph ph-check wb-present-pick-check";
        mark.setAttribute("aria-hidden", "true");
        row.append(mark);
      }
    },
  };

  function wbPresentLaserButton() {
    if (document.getElementById("wb-present-laser")) return;
    const button = smallButton("ph:cursor-click", "Laser pointer (L)", () => {});
    button.id = "wb-present-laser";
    button.setAttribute("aria-pressed", "false");
    (document.getElementById("wb-present-fold") || document.getElementById("wb-present-end"))?.before(button);
    wbLaser.menu();
  }

  function wbPresentLaser(on = null) {
    const container = wbInstances.container();
    const show = on ?? !container?.classList.contains("wb-laser-on");
    if (!container || (show && !wbPresent)) return;
    //: The tool's cursor is set inline (`updateWbCursor`), so it is kept and
    //: swapped inline too: the dot is the pointer while the laser is on.
    if (show && !container.classList.contains("wb-laser-on")) {
      wbPresentLaser.cursor = container.style.cursor;
      container.style.cursor = "none";
    } else if (!show && container.classList.contains("wb-laser-on")) {
      container.style.cursor = wbPresentLaser.cursor || "";
    }
    container.classList.toggle("wb-laser-on", show);
    document.getElementById("wb-present-laser")?.setAttribute("aria-pressed", String(show));
    let layer = document.getElementById("wb-laser-layer");
    if (show && !layer) {
      layer = document.createElement("div");
      layer.id = "wb-laser-layer";
      layer.className = "wb-laser-layer";
      layer.setAttribute("aria-hidden", "true");
      const head = document.createElement("span");
      head.className = "wb-laser-head";
      head.hidden = true;
      layer.append(head);
      document.body.append(layer);
      wbLaser.apply();
      container.addEventListener("pointermove", wbLaserTrail);
      container.addEventListener("pointerleave", wbLaserLeave);
    }
    if (!show && layer) {
      container.removeEventListener("pointermove", wbLaserTrail);
      container.removeEventListener("pointerleave", wbLaserLeave);
      layer.remove();
    }
    if (on === null) wbAnnounce(show ? "Laser pointer on." : "Laser pointer off.");
  }

  function wbLaserTrail(event) {
    const layer = document.getElementById("wb-laser-layer");
    if (!layer) return;
    //: The head is the pointer itself: one element that follows every move and
    //: is never faded, so it cannot flicker when the pointer slows or stops.
    const head = layer.firstElementChild;
    if (head?.classList.contains("wb-laser-head")) {
      head.style.transform = `translate(${event.clientX}px, ${event.clientY}px)`;
      head.hidden = false;
    }
    //: reduced motion has no trail, whatever was chosen: the head alone shows
    //: where the pointer is.
    if (!wbLaser.prefs().trail || reducedMotionWanted()) return;
    const dot = document.createElement("span");
    dot.className = "wb-laser-dot";
    dot.style.left = `${event.clientX}px`;
    dot.style.top = `${event.clientY}px`;
    dot.addEventListener("animationend", () => dot.remove(), { once: true });
    // Under reduced motion no animation runs, so animationend never fires.
    setTimeout(() => dot.remove(), 800);
    layer.append(dot);
    while (layer.childElementCount > 48) layer.firstElementChild.remove();
  }

  function wbLaserLeave() {
    const head = document.querySelector("#wb-laser-layer .wb-laser-head");
    if (head) head.hidden = true;
  }

  function wbStopPresenting() {
    if (!wbPresent) return;
    const { wasFull, camera, fitted, focus, cursor, asleep } = wbPresent;
    for (const el of asleep || []) el.inert = false;
    wbStartPresenting.notes.end();
    wbPresentRingAt(null);
    wbStartPresenting.stage(null);
    wbPresent = null;
    wbPresentLaser(false);
    const board = wbInstances.container();
    if (board) board.style.cursor = cursor || "";
    wbMapEndStudy();
    wbMapBuild.end();
    closeActionMenus();
    document.getElementById("wb-present-count")?.replaceChildren();
    document.querySelector(".wb-present-page")?.remove();
    const host = document.getElementById("library-view-whiteboard");
    host?.classList.remove("wb-presenting");
    host?.removeEventListener("pointermove", wbPresentCursorWake);
    wbPresentCursorWake();
    wbPresentApplyFold(false);
    document.getElementById("wb-present-bar")?.classList.add("hidden");
    if (!wasFull) toggleWhiteboardFullscreen(false);
    const container = wbInstances.container();
    if (container && camera) d3.select(container).call(wbZoom.transform, camera);
    if ((wbFit.on = fitted)) wbRefitIfFitted(); // a panel may have shut since that view was fitted
    //: Only an element on screen: Present starts from a menu item, in a menu that
    //: has closed by now, and focusing it left focus on `<body>` (boardfix-1108).
    const back = focus && document.contains(focus) && focus.getClientRects().length ? focus : container;
    (back ?? container)?.focus?.({ preventScroll: true });
  }

  //: **The slide is a view** (the owner, 2026-12-13: "the drag buttons and the hover anchor points on the
  //: edges still show"). One state, `.wb-presenting` on the host (presenting and a board's History), and one
  //: capture listener per press type ahead of every board handler: a press, a double-click or a right-click on
  //: the canvas reaches nothing, so no selection, marquee, new text box or edit menu. The sheet hides what a
  //: stray state could still draw; the bar sits outside the canvas and keeps its own presses.
  const WB_VIEW_ONLY_EVENTS = ["pointerdown", "mousedown", "touchstart", "click", "dblclick", "contextmenu"];
  //: With Ctrl or Cmd: select all, undo, redo, cut, copy, paste, duplicate, group.
  const WB_VIEW_ONLY_KEYS = new Set(["a", "z", "y", "x", "c", "v", "d", "g"]);
  function wbViewOnlyGate(event) {
    if (!event.currentTarget.classList.contains("wb-presenting")) return;
    if (!event.target.closest?.(".whiteboard-container")) return;
    event.stopPropagation();
    if (event.type !== "touchstart" && event.cancelable) event.preventDefault();
  }
  //: touchstart only stops propagation (cancelling it would kill the pinch), so it alone is passive.
  for (const type of WB_VIEW_ONLY_EVENTS) {
    document.getElementById("library-view-whiteboard")?.addEventListener(type, wbViewOnlyGate, { capture: true, passive: type === "touchstart" });
  }

  //: **A soft ring on what the pointer or Tab is on** (the same report: "maybe on hover a soft border can
  //: show to help draw attention ... which can be togglable"). One `.wb-present-ring` over the board, placed
  //: on the item's drawn box, so every kind (sticky, text, shape, ink, image, topic) gets the same corner; the
  //: frame being shown is the slide, so it never rings. On unless turned off: O or the bar's menu, kept in this browser.
  const WB_PRESENT_RING_KEY = "wb-present-ring";
  function wbPresentRingOn() {
    return prefs.get(WB_PRESENT_RING_KEY, "1") === "1";
  }

  function wbPresentRingToggle(on = !wbPresentRingOn()) {
    prefs.set(WB_PRESENT_RING_KEY, on ? "1" : "0");
    wbLaser.menu();
    if (!on) wbPresentRingAt(null);
  }

  function wbPresentRingItems() {
    const out = wbLinkCandidates();
    for (const o of wbState.objects || []) if (o.kind === "image" || o.kind === "diagram") out.push(["object", o]);
    return out.filter(([kind, item]) => !wbHiddenOnBoard(kind, item));
  }

  function wbPresentRingEl(kind, item) {
    const el = kind === "sketch" ? document.querySelector(WB_SELECTOR_BY_KIND.sketch(item.id)) : wbItemElement(kind, item.id);
    //: A topic Build up has not shown yet is on the board but not on the slide.
    if (!el || !el.getClientRects().length || getComputedStyle(el).visibility === "hidden" || Number(getComputedStyle(el).opacity) < 0.1) return null;
    return el;
  }

  function wbPresentRingAt(hit) {
    const container = wbInstances.container();
    let ring = container?.querySelector(":scope > .wb-present-ring");
    const el = hit && wbPresent && wbPresentRingOn() ? wbPresentRingEl(...hit) : null;
    if (!el) {
      ring?.classList.remove("is-on");
      return false;
    }
    if (!ring) {
      ring = document.createElement("div");
      ring.className = "wb-present-ring";
      ring.setAttribute("aria-hidden", "true");
      container.append(ring);
    }
    const r = el.getBoundingClientRect();
    const c = container.getBoundingClientRect();
    const pad = 4;
    Object.assign(ring.style, { left: `${r.left - c.left - pad}px`, top: `${r.top - c.top - pad}px`, width: `${r.width + pad * 2}px`, height: `${r.height + pad * 2}px` });
    ring.classList.add("is-on");
    return true;
  }

  //: The smallest item under the point, so a sticky on a shape rings the sticky.
  function wbPresentRingFollow(event) {
    if (!wbPresent || !wbPresentRingOn() || !event.target.closest?.(".whiteboard-container")) return;
    const [x, y] = wbClientToBoard(event.clientX, event.clientY);
    let best = null;
    let area = Infinity;
    for (const [kind, item] of wbPresentRingItems()) {
      const box = wbItemBBox(kind, item);
      if (!box) continue;
      const rot = wbItemRotation(kind, item);
      const p = rot ? wbRotatePoint({ x, y }, wbBoxCenter(box), -rot) : { x, y };
      if (p.x < box.minX || p.x > box.maxX || p.y < box.minY || p.y > box.maxY) continue;
      const a = (box.maxX - box.minX) * (box.maxY - box.minY);
      if (a < area) [best, area] = [[kind, item], a];
    }
    wbPresentRingAt(best);
  }
  document.getElementById("library-view-whiteboard")?.addEventListener("pointermove", wbPresentRingFollow);

  //: Tab on the canvas walks the slide's items in reading order with the ring, and says each one; past the
  //: last it leaves for the bar. The board's own walk selects, so it never runs here.
  function wbPresentRingWalk(dir) {
    const step = wbPresent?.steps[wbPresent.at]?.box();
    if (!step || !wbPresentRingOn()) return false;
    const rowOf = (box) => Math.round(box.minY / 60);
    const items = wbPresentRingItems()
      .map(([kind, item]) => ({ kind, item, box: wbItemBBox(kind, item) }))
      .filter(({ kind, item, box }) => {
        if (!box) return false;
        const cx = (box.minX + box.maxX) / 2, cy = (box.minY + box.maxY) / 2;
        return cx >= step.x && cx <= step.x + step.w && cy >= step.y && cy <= step.y + step.h && wbPresentRingEl(kind, item);
      })
      .sort((a, b) => rowOf(a.box) - rowOf(b.box) || a.box.minX - b.box.minX);
    const at = (wbPresent.ringAt ?? (dir > 0 ? -1 : items.length)) + dir;
    wbPresent.ringAt = at >= 0 && at < items.length ? at : null;
    if (wbPresent.ringAt === null) {
      wbPresentRingAt(null);
      return false;
    }
    const { kind, item } = items[at];
    wbPresentRingAt([kind, item]);
    wbAnnounce(`${wbItemSpokenName(kind, item)}, ${at + 1} of ${items.length}`);
    return true;
  }

  //: While it runs the keys are the presentation's, ahead of the board's own
  //: (capture, on the window): an arrow walks the slides rather than nudging,
  //: and a tool letter does nothing at all rather than changing a hidden tool.
  window.addEventListener("keydown", (event) => {
    if (!wbPresent) return;
    //: The board's edit keys do nothing on a slide (`wbViewOnlyGate`); the browser's own (Ctrl+R) keep theirs.
    if ((event.ctrlKey || event.metaKey) && WB_VIEW_ONLY_KEYS.has(event.key.toLowerCase()) && !event.target.closest?.("input, textarea, .value-field")) {
      event.preventDefault();
      event.stopImmediatePropagation();
      return;
    }
    if (event.ctrlKey || event.metaKey || event.altKey) return;
    //: A number being typed in the bar's page field keeps its own keys (value-field.js).
    if (event.target.closest?.(".value-field")) return;
    //: An open menu's or colour picker's own keys (Tab, arrows, Enter, Escape) are not the slides'.
    if (event.target.closest?.(".action-menu")) return;
    if (event.target.id === "wb-present-notes-text") return wbStartPresenting.notes.key(event);
    const step = {
      ArrowRight: 1, ArrowDown: 1, PageDown: 1, " ": 1, Enter: 1,
      ArrowLeft: -1, ArrowUp: -1, PageUp: -1,
    }[event.key];
    if (event.key === "Tab") {
      if (event.target !== wbInstances.container()) return;
      event.stopImmediatePropagation();
      if (wbPresentRingWalk(event.shiftKey ? -1 : 1)) event.preventDefault();
      return;
    }
    //: While the page picker is open its own keys rule (arrows, Home, End, Enter,
    //: Esc); the presentation's shortcuts wait, and Esc closes the menu first.
    const picker = document.querySelector(".action-menu:not(.hidden)");
    if (picker && document.getElementById("wb-present-count")?.contains(picker._escapedOpener || picker.parentElement)) {
      if (event.key === "Escape" && !picker.contains(event.target)) {
        event.preventDefault();
        event.stopImmediatePropagation();
        closeActionMenus();
        document.getElementById("wb-present-pick")?.focus({ preventScroll: true });
      }
      return;
    }
    event.preventDefault();
    event.stopImmediatePropagation();
    //: Enter and Space on a focused bar button press that button, here rather
    //: than by the browser: the board's own Space (pan) would cancel it.
    const button = (event.key === "Enter" || event.key === " ") && event.target.closest?.("#wb-present-bar button, #wb-present-handle");
    if (button) {
      if (!button.disabled) button.click();
      return;
    }
    //: Studying, Enter and Space draw the answer before they move on.
    const asking = wbStudy.on && !document.getElementById("wb-study-show")?.classList.contains("hidden");
    if (asking && (event.key === "Enter" || event.key === " ")) {
      wbMapStudyShow();
      return;
    }
    //: The letters: laser, hide the bar, the ring, the speaker notes.
    const letters = { l: wbPresentLaser, h: () => wbPresentFold(), o: wbPresentRingToggle, n: () => wbStartPresenting.notes.toggle() };
    if (event.key === "Escape") wbStopPresenting();
    else if (letters[event.key.toLowerCase()]) letters[event.key.toLowerCase()]();
    else if (event.key === "Home") wbPresentShow(0);
    else if (event.key === "End") wbPresentShow(wbPresent.steps.length - 1);
    else if (step) wbPresentShow(wbPresent.at + step);
  }, true);

  //: The top bar's Present: the View menu's row, one click from the canvas.
  document.addEventListener("click", (event) => {
    if (event.target.closest?.("#wb-present-btn") && !wbPresent) wbStartPresenting();
  });

  //: The bar's three, by delegation: the script can run before the bar is parsed.
  document.addEventListener("click", (event) => {
    const button = event.target.closest?.("#wb-present-bar button, #wb-present-handle");
    if (!button || !wbPresent) return;
    if (button.id === "wb-present-fold" || button.id === "wb-present-handle") {
      wbPresentFold(button.id === "wb-present-fold");
      return;
    }
    if (button.id === "wb-present-prev") wbPresentShow(wbPresent.at - 1);
    else if (button.id === "wb-present-next") wbPresentShow(wbPresent.at + 1);
    else if (button.id === "wb-present-end") wbStopPresenting();
    else if (button.id === "wb-present-laser") wbPresentLaser();
    else if (button.id === "wb-present-notes-btn") wbStartPresenting.notes.toggle();
    else if (button.id === "wb-study-show") wbMapStudyShow();
    else if (button.id === "wb-study-knew") wbMapStudyMark(true);
    else if (button.id === "wb-study-missed") wbMapStudyMark(false);
  });

  //: The file's surface: what other files call (L286).
  //: The sweeps' hands on its own names (scratchpad/ui-sweeps/wb1005-pages), on a name already shared so
  //: the shared scope does not grow (test_global_scope_ratchet). Nothing in the app reads it.
  wbStartPresenting.sweep = { steps: wbPresentSteps };
  Object.assign(window, { wbFramesInOrder, wbStartPresenting, wbPresentShow, wbStopPresenting });
})();

// Folded in whole from whiteboard-map-propose.js (L-general-111: the boards pack's request count); nothing below runs before this file loads.
// make a map of these notes, with the proposal shown for review first.
// Moved out of whiteboard-export.js whole for the file size cap (L624); loads right after it.
(() => {
  //: **Make a map of these notes** (MINDMAP_PLAN.md §5 item 15).
  //:
  //: Three steps, in the order a person would say them: pick the notes, look at
  //: what came back, then create it. The middle step is the whole point, and it
  //: is `generate_diagram`'s and the note extractor's own preview-before-commit
  //: convention: `POST /boards/propose` writes nothing at all, so a proposal
  //: that is wrong costs a Cancel rather than a board to go and delete.
  //:
  //: The proposal is shown as **the outline itself, editable**, rather than as a
  //: rendered tree with controls to rearrange it. It is the same indented text
  //: the Markdown export writes and the import reads, a person can retype a line
  //: or delete three of them faster than any node editor would let them, and the
  //: map is one keystroke from being editable properly anyway once it exists.
  //:
  //: `source` says who wrote it. A local 4B model asked for an outline answers
  //: with a paragraph often enough that the server falls back to the notebook's
  //: own filing, and a proposal that quietly claimed to be the model's when it
  //: was not would make the model look better than it is, which is exactly the
  //: kind of thing this app does not do.
  async function wbGenerateMapFromNotes() {
    const chosen = await pickNotesDialog("Which notes should the map be built from?", {
      confirmLabel: "Propose a map",
    });
    if (!chosen || !chosen.length) return;

    toast("Working out a shape for those notes…");
    let proposal = null;
    try {
      proposal = await apiJson("/whiteboard/boards/propose", {
        method: "POST",
        body: JSON.stringify({ note_ids: chosen.map((note) => note.id) }),
      });
    } catch (error) {
      toast(error.message || voiceLine("failed", "propose a map from those notes"), true);
      return;
    }

    const accepted = await wbReviewMapProposal(proposal);
    if (!accepted) return;
    try {
      const board = await apiJson("/whiteboard/boards/generate", {
        method: "POST",
        body: JSON.stringify({
          name: accepted.name,
          outline: accepted.outline,
          note_ids: proposal.note_ids,
        }),
      });
      window.wbLastCreatedBoard = board;
      toast(`Made “${board.title}”: ${nounCount(board.object_count, "topic")}.`);
      // Straight into the map, for the same reason the import opens what it
      // imported: landing back on an unchanged-looking list is how a thing that
      // worked reads as a thing that did not.
      await openWhiteboardBoard(board.id);
      await wbMapTidyFresh();
    } catch (error) {
      toast(error.message || voiceLine("failed", "create that map"), true);
    }
  }

  //: The middle step: the proposal, as text, with a name beside it.
  //:
  //: Its own dialog rather than `promptDialog` because the thing being reviewed is a block of lines, not a value: a
  //: single-line input for a twenty-line outline would make the one step that exists for reading it the one step that
  //: cannot show it.
  function wbReviewMapProposal(proposal) {
    return new Promise((resolve) => {
      const overlay = document.createElement("div");
      overlay.className = "modal-overlay confirm-overlay";
      overlay.setAttribute("role", "dialog");
      overlay.setAttribute("aria-modal", "true");
      overlay.setAttribute("aria-label", "Review the proposed map");

      const card = document.createElement("div");
      card.className = "card modal-card confirm-card wb-proposal-card";

      const said = document.createElement("p");
      said.className = "muted";
      //: Three fallbacks, three sentences. "Your model is not running" is
      //: something the reader can go and fix; "the model answered with a
      //: paragraph" is something about the model they chose; and reporting
      //: either as the other is the kind of small dishonesty that teaches
      //: people not to read these lines at all.
      const because = {
        model: "Proposed by your local model",
        offline: "Grouped by how they are filed, because no local model is running",
        unusable: "Grouped by how they are filed, because the model did not answer with an outline",
        failed: "Grouped by how they are filed, because the model could not be reached",
      };
      const counted = nounCount(proposal.notes, "note");
      said.textContent = `${because[proposal.reason] || because.offline}, from ${counted}. Edit anything here before it is created.`;

      const name = document.createElement("input");
      name.type = "text";
      name.value = proposal.name || "";
      name.setAttribute("aria-label", "What to call the map");

      const outline = document.createElement("textarea");
      outline.className = "wb-proposal-outline";
      outline.value = proposal.outline || "";
      outline.rows = 12;
      outline.spellcheck = false;
      outline.setAttribute("aria-label", "The proposed outline, one topic per line");

      const { close, open } = dialogLife(overlay, resolve, { leave: null });
      // Escape only. Enter is a newline in a textarea, which is the whole point
      // of this dialog being one.

      const row = document.createElement("div");
      row.className = "row confirm-actions";
      row.append(
        smallButton("Cancel", "Cancel", () => close(null)),
        smallButton("Create the map", "Create the map", () => {
          const text = outline.value.trim();
          if (!text) {
            toast("There is nothing in the outline to build.", "info");
            return;
          }
          close({ name: name.value.trim() || proposal.name || "Generated map", outline: text });
        }, false)
      );
      card.append(dialogHead("Review the map before it is made", () => close(null)), said, name, outline, row);
      overlay.appendChild(card);
      open();
      outline.focus();
    });
  }
  Object.assign(window, { wbGenerateMapFromNotes });
})();
