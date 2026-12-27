(() => {
  // whiteboard-menus.js: the board's menus (open, close, clip) and its keyboard shortcuts; a section of initWhiteboard (L634).
  // Wrapped: initWhiteboard calls it once, passing the names it shares; nothing here runs at load.
  //: A keyboard open puts the focus on the first row, and ArrowDown on a closed button opens it (L-whiteboard-100).
  function wbFocusMenuFirst(menu) {
    menu.querySelector('[role="menuitem"]:not([disabled]), button:not([disabled])')?.focus();
  }
  function wbOpenMenuByArrow(toggle, menu, open) {
    toggle.addEventListener("keydown", (e) => {
      if (e.key !== "ArrowDown" || !menu.classList.contains("hidden")) return;
      e.preventDefault();
      open(toggle, menu);
      wbFocusMenuFirst(menu);
    });
  }

  function wbInitMenusPart1() {
    // Asked for directly: the toolbar should be adjustable as a sidebar, not
    // only a bottom bar. `data-dock` drives the CSS (row vs. column layout,
    // which edge it's pinned to); persisted so the choice survives a reload
    // the same way panel positions already do.
    // **Three grouped menus in the top bar, Insert, View, Board.** Asked
    // for: "add more features in the top bar and spread them out in grouped
    // section dropdowns." One `.wb-board-menu-wrap` per menu; opening one
    // closes the others; an outside click or Escape (capture phase: the
    // board's own keydown swallows Escape from a focused toolbar button)
    // closes all. The Insert menu reuses the dock's own tool buttons so the
    // two can never disagree about what a sticky or a text box is.
    //: Each menu is held by reference rather than found again through its wrap:
    //: once `escapeMenuIfClipped` has moved it to <body> it is no longer inside
    //: the wrap at all, and a `wrap.querySelector` close would find nothing and
    //: leave the menu open for good.
    const boardMenus = [...document.querySelectorAll(".wb-board-menu-wrap")]
      .map((wrap) => ({ toggle: wrap.querySelector("[data-wb-menu-toggle]"), menu: wrap.querySelector(".wb-board-menu") }))
      .filter((pair) => pair.toggle && pair.menu);
    for (const { menu, toggle } of boardMenus) {
      wbFoldMenuSubmenus(menu);
      wbStampMenuRoles(menu);
      //: The arrow keys, Home and End, from the same function every other menu
      //: in the app uses (`wireMenuKeyboard`, app.js). Measured before it was
      //: called here (`scratchpad/ui-sweeps/wbtopbar.js`): all five top-bar
      //: menus opened with `role="menu"` and not one `role="menuitem"` in them,
      //: so a screen reader was told "menu, 0 items", and ArrowDown moved the
      //: focus nowhere. Tab stepped through the items, because they are buttons,
      //: which is why nobody driving it with a mouse ever saw this.
      wireMenuKeyboard(menu, toggle);
    }
    const closeAllWbMenus = () => {
      //: A flyout lives at <body> while open, so it is found there, not in a menu.
      for (const sub of document.querySelectorAll(".submenu.wb-board-menu:not(.hidden)")) {
        sub.classList.add("hidden");
        sub._escapedOpener.setAttribute("aria-expanded", "false");
        restoreEscapedMenu(sub);
      }
      for (const { toggle, menu } of boardMenus) {
        menu.classList.add("hidden");
        toggle.setAttribute("aria-expanded", "false");
        //: A nested level (under 820) reopens at the menu's top rows.
        for (const open of menu.querySelectorAll(".menu-group-open")) open.classList.remove("menu-group-open");
        menu.classList.remove("menu-nested");
        // Back where it lives, and the stylesheet's own cap back: the next open
        // measures from scratch rather than from a stale number.
        restoreEscapedMenu(menu);
        menu.style.maxHeight = "";
      }
    };
    const panelSwitches = [
      ["wb-panel-overview", "wb-navigator", () => wbToggleNavigator()],
    ];
    function syncPanelSwitches() {
      for (const [switchId, panelId] of panelSwitches) {
        const sw = document.getElementById(switchId);
        const panel = document.getElementById(panelId);
        if (sw && panel) sw.checked = !panel.classList.contains("hidden");
      }
      const grid = document.getElementById("wb-view-grid");
      if (grid) grid.checked = wbGridType() !== "none";
    }
    //: **A top-bar menu stays inside the window and scrolls when it is taller.**
    //:
    //: Reported with a screenshot of the View menu (INBOX 43): the menus "clip
    //: at the bottom of the panel and do not scroll". A cap alone was not the
    //: whole story: measured at 1280x640 with a board open, View and Arrange
    //: both ended at y=628 inside a 640px window, correctly capped, while
    //: `#library-view-whiteboard` (`overflow: hidden`) ends at y=579, so the
    //: last 49px of each menu were cut off by an ancestor and unreachable,
    //: scrollbar or no scrollbar. Escaping that ancestor is what fixed it.
    //:
    //: `escapeAndCapMenu` (menus.js) is that fix, and `details.dock-menu`'s too:
    //: this file used to hold its own copy of it, identical down to the margin
    //: and the 120px floor, which is how a later improvement to one of them
    //: would have missed the other. It is deliberately not the same recipe as
    //: `wireEscapedActionMenu`'s `place()`, which positions its menu itself;
    //: these menus keep the position the stylesheet gives them whenever nothing
    //: clips them, and only their height is decided. The reasons are written out
    //: at both functions in app.js.
    //: The open is one named function rather than the body of each toggle's
    //: listener: it shows the menu and then measures it, which is one layout
    //: per click and unavoidable, but written inside the loop that binds the
    //: listeners it read as a write-then-read per turn to
    //: `test_no_loop_reads_layout_after_writing_style`, which cannot tell a
    //: listener body from the loop's own.
    function toggleBoardMenu(toggle, menu) {
      const wasHidden = menu.classList.contains("hidden");
      closeAllWbMenus();
      if (wasHidden) {
        menu.classList.remove("hidden");
        toggle.setAttribute("aria-expanded", "true");
        // Before the measurement: a switch's own state can change how tall
        // the list is.
        syncPanelSwitches();
        wbMapFoldToLevel.sync();
        wbSyncCommandRows(menu);
        escapeAndCapMenu(menu, toggle);
        //: **Hung from what opened it, every one of them** (INBOX 396). A
        //: top-bar menu escaped to <body> went through `placeEscapedMenu`'s
        //: last resort when the window could not hold it below or above its
        //: button, and was pinned across the button instead: measured, Arrange
        //: at 1440x600 drew from 99 to 592 over its own toggle and the top
        //: bar, and at 1280x520 Insert, Arrange and Board did the same. The
        //: context bar's menu already had the fix; the top bar's use it with
        //: their own toggle as the edge, so each opens under its button and
        //: scrolls inside the room there (`wbmenuroom.js`).
        const edge = menu.id === "wb-context-menu" ? document.getElementById("wb-context") : toggle;
        wbKeepMenuBesideBar(menu, edge);
        if (menu.classList.contains("wb-map-strip-menu")) wbMapStripMenuOffTopic(menu, toggle);
      }
    }
    for (const { toggle, menu } of boardMenus) {
      toggle.addEventListener("click", (e) => {
        e.stopPropagation();
        toggleBoardMenu(toggle, menu);
        if (e.detail === 0 && e.isTrusted && !menu.classList.contains("hidden")) wbFocusMenuFirst(menu);
      });
      wbOpenMenuByArrow(toggle, menu, toggleBoardMenu);
    }
    document.addEventListener("click", (e) => {
      if (e.target.closest(".wb-board-menu, .wb-board-menu-wrap")) return;
      // A Panels switch forwards to the top bar's own toggle with a synthetic
      // `.click()`, which bubbled here as an "outside" click and shut the
      // menu the moment a switch was used (reported). Only a real pointer
      // or keyboard click outside the menu closes it.
      if (!e.isTrusted) return;
      closeAllWbMenus();
    });
    return { boardMenus, closeAllWbMenus, panelSwitches, syncPanelSwitches };
  }

  function wbInitMenusPart2({ boardMenus, closeAllWbMenus, panelSwitches, syncPanelSwitches }) {
    document.addEventListener("keydown", (e) => {
      //: In a flyout (or a nested level) Escape is the flyout's: it closes back to its row.
      if (e.key !== "Escape" || document.activeElement.closest(".submenu.wb-board-menu:not(.hidden)")) return;
      //: Escape hands the focus back to the toggle that opened the menu, which
      //: is the half of the contract that was missing: the menu closed and the
      //: focus stayed on the item that had just vanished, so the next Tab
      //: started from the top of the document. The toggle is read *before* the
      //: close, because closing clears the state that says which one was open.
      //: Only when the focus is in the menu or on its own toggle: Escape is a
      //: board-wide key (it leaves full screen, it drops a selection), and a
      //: press with the focus on the canvas must not pull it into the bar.
      const open = boardMenus.find(({ menu }) => !menu.classList.contains("hidden"));
      const inside = open && (open.menu.contains(document.activeElement) || document.activeElement === open.toggle);
      closeAllWbMenus();
      if (inside) open.toggle.focus();
      //: **With a menu open, Escape closes the menu and nothing else.** It went
      //: on to the board's own Escape, which drops the selection: measured, a
      //: text box selected, its More menu or Arrange opened, one Escape, and
      //: the menu, the selection and the context bar were all gone, so the next
      //: press on the bar's More landed on the canvas (`wbmenuroom.js`). One key
      //: undoes one thing, the innermost, as it does in every editor.
      if (open) {
        e.preventDefault();
        e.stopPropagation();
      }
    }, true);
    // Edit / Arrange menu items forward to the control that already owns the
    // action (`data-wb-click`), so a menu can never drift from the dock, the
    // drawer or the selection bar. `data-wb-fn` is for the one action with
    // no button of its own.
    document.addEventListener("click", (e) => {
      //: `.wb-menu-item` as well as the two forwarding attributes: an item that
      //: owns its own listener (Rename, New board, the two map rows) used to
      //: leave the menu standing open behind the dialog it had just opened,
      //: because only the forwarding items closed it.
      //: `[data-wb-closes]` is the six action rows drawn as a label and a button
      //: (Export, Clear, Add to a note, Map to document, Copy app link, Delete):
      //: they left the menu open over the dialog or picker they opened, which at
      //: 390 wide covered its middle (tests/test_wb_menu_rows_close.py).
      const item = e.target.closest(".wb-board-menu [data-wb-click], .wb-board-menu [data-wb-fn], .wb-board-menu [data-wb-cmd], .wb-board-menu .wb-menu-item, .wb-board-menu [data-wb-closes]");
      if (!item) return;
      e.stopPropagation();
      closeAllWbMenus();
      //: A row named after a command in `WB_COMMANDS` (whiteboard-commands.js).
      if (item.dataset.wbCmd) { wbRunCommand(item.dataset.wbCmd); return; }
      if (item.dataset.wbFn === "select-all") { wbSelectAllItems(); return; }
      if (item.dataset.wbClick) document.getElementById(item.dataset.wbClick)?.click();
    });
    //: **A board can change its mind.** Reported: "when I press the boards
    //: dropdown to change boards, I cant tell which one is a whiteboard and
    //: which one is a mindmap". The picker has grouped the two kinds under
    //: `<optgroup>` since MINDMAP_PLAN §5 item 12, and it can only group boards
    //: that say which kind they are: `_board_settings` defaults every board that
    //: predates maps to "board", which is the right default and the wrong answer
    //: for a board somebody has been using as a map ever since. The route has
    //: taken a `type` from the beginning (`rename_board`, "also where a board
    //: becomes a map and back"); nothing in the app ever sent one.
    //:
    //: The default scratch board has no note behind it and so no settings to
    //: store, which is why the control says so rather than failing quietly.
    document.getElementById("wb-board-kind")?.addEventListener("click", async () => {
      closeAllWbMenus();
      const boardId = window.currentBoardId ?? null;
      if (!boardId) {
        toast("The default board cannot change kind. Make a new board to start a mind map.", "info");
        return;
      }
      const becomingMap = !wbIsMap();
      try {
        await apiJson(`/whiteboard/boards/${boardId}`, {
          method: "PUT",
          body: JSON.stringify({ type: becomingMap ? "map" : "board" }),
        });
      } catch (error) {
        toast(error.message || "That board could not be changed.", true);
        return;
      }
      //: Reopened rather than patched in place: the two kinds draw different
      //: chrome, different tools and a different renderer, and a half-switched
      //: board is the shape of bug this file has had before.
      await openWhiteboardBoard(boardId);
      wbBoardPutStep(becomingMap ? "Made the board a mind map" : "Made the map a whiteboard", boardId, { type: becomingMap ? "board" : "map" }, { type: becomingMap ? "map" : "board" }, true);
      toast(becomingMap ? "Now a mind map." : "Now a whiteboard.");
    });

    document.getElementById("wb-insert-menu")?.addEventListener("click", (e) => {
      const choice = e.target.closest("[data-wb-insert]");
      if (!choice) return;
      closeAllWbMenus();
      const what = choice.dataset.wbInsert;
      //: Enter on the item (detail 0) is not a pointer that can click the board
      //: next, so a sticky note, text box or frame is placed where the view is
      //: centred (audit U3), not left as an armed tool on a dropped focus.
      const byKey = e.detail === 0 && { sticky: wbCreateSticky, text: wbCreateTextBox, frame: wbCreateFrame }[what];
      if (byKey) byKey(...wbViewCentre(true));
      else if (what === "image") document.getElementById("wb-add-image")?.click();
      else if (what === "note") document.getElementById("wb-add-note")?.click();
      else document.querySelector(`#wb-tool-group [data-tool="${what}"]`)?.click();
    });

    // **What is drawn round the canvas, on or off, in one place** (the View
    // menu). Toolbar on the selection is a preference: off means the bar never
    // opens, even with a selection; the class is read by CSS. The sidebar, the
    // Format panel and Find have their own buttons, so they are not here too.
    const propsPref = document.getElementById("wb-panel-props");
    const viewHost = document.getElementById("library-view-whiteboard");
    //: The class and the switch now govern the context bar, which is what
    //: replaced the drawer this preference was written for. The storage key is
    //: unchanged on purpose: a person who turned the drawer off once should not
    //: have the new surface turn itself back on under them.
    const applyPropsPref = (on) => {
      viewHost?.classList.toggle("wb-hide-context", !on);
      if (propsPref) propsPref.checked = on;
    };
    applyPropsPref(prefs.get("wb-panel-props", null) !== "off");
    propsPref?.addEventListener("change", () => {
      prefs.set("wb-panel-props", propsPref.checked ? "on" : "off");
      applyPropsPref(propsPref.checked);
    });
    document.getElementById("wb-view-grid")?.addEventListener("change", (e) => wbFmtState.look.grid(e.target.checked));
    for (const [switchId, , toggle] of panelSwitches) {
      document.getElementById(switchId)?.addEventListener("change", () => {
        toggle();
        syncPanelSwitches();
      });
    }

    const toolsPanel = document.getElementById("wb-tools-panel");
    const dockToggle = document.getElementById("wb-dock-toggle");
    return { dockToggle, toolsPanel, viewHost };
  }

  function wbInitMenusPart3({ dockToggle, toolsPanel, undoBtn, updateWbCursor, viewHost }) {
    if (toolsPanel && dockToggle) {
      const applyDock = (dock) => {
        toolsPanel.dataset.dock = dock;
        //: On the view too, so the board's sidebar can stand beside a side dock
        //: rather than over it (INBOX 596; 07-whiteboard-misc.css).
        viewHost?.setAttribute("data-wb-dock", dock);
        dockToggle.checked = dock === "side";
      };
      applyDock(prefs.get("wb-toolbar-dock", null) || "bottom");
      dockToggle.addEventListener("change", () => {
        const next = dockToggle.checked ? "side" : "bottom";
        prefs.set("wb-toolbar-dock", next);
        applyDock(next);
      });
    }

    //: **Toasts stand above the bottom dock** (dogfood 2026-10-25 item 22: a
    //: "Created" toast sat over the dock's right end for six seconds at 1280
    //: and over most of it at 700). The dock's height changes with the window
    //: (46px on one row, 101 on two), so the toast box's `bottom` is set from
    //: where the dock's top really is. Cleared whenever the dock is hidden
    //: (another tab, the board closed), docked at the side, or the window is a
    //: phone's (under 600, whose toasts have their own place), which leaves
    //: the stylesheet's placement as it was.
    if (toolsPanel) {
      const liftRead = () => {
        const box = toolsPanel.getBoundingClientRect();
        const low = box.width > 0 && toolsPanel.dataset.dock !== "side" && window.innerWidth >= 600
          && box.top > window.innerHeight / 2;
        return low ? `calc(${Math.round(window.innerHeight - box.top)}px + var(--space-2))` : "";
      };
      const liftWrite = (bottom) => {
        const toastBox = document.getElementById("toast-box");
        if (toastBox) toastBox.style.bottom = bottom;
      };
      //: Both in the one resize phase (prefs.js): the dock's own size read with the panel metrics' reads,
      //: before their writes (whiteboard-pan.js), and the window's.
      observeSize(toolsPanel, { read: liftRead, write: liftWrite });
      onViewportResize({ read: liftRead, write: liftWrite });
    }

    // **The ink swatch on the rail is the drawing colour** (WHITEBOARD_PLAN.md
    // decision 1). It was a row in the properties drawer as well until Phase 2
    // removed that drawer; one control for one setting, on the surface that
    // holds the tool it belongs to.
    //
    // `input` as well as `change`: a native colour picker fires `input`
    // continuously while a colour is being dragged and `change` once at the end,
    // and a swatch that only catches up when the dialog closes is exactly the
    // "does this control do anything" read this group exists to fix.
    const railInk = document.getElementById("wb-rail-ink");
    if (railInk) {
      railInk.value = window.currentStrokeColor;
      for (const type of ["input", "change"]) {
        railInk.addEventListener(type, (e) => {
          window.currentStrokeColor = e.target.value;
          prefs.set("wb-stroke-color", e.target.value);
          updateWbCursor();
        });
      }
    }

    if (undoBtn) {
      undoBtn.disabled = true;
      undoBtn.addEventListener("click", wbUndo);
    }
    const redoBtn = document.getElementById("wb-redo");
    if (redoBtn) {
      redoBtn.disabled = true;
      redoBtn.addEventListener("click", wbRedo);
    }

    // Keyboard shortcuts, asked for as part of the wider usability pass: a
    // toolbar of eight icon buttons is not obviously faster than the tool you
    // already have your hand on, and every serious drawing app (Figma,
    // Excalidraw, tldraw) uses this exact letter set for exactly that reason, 
    // muscle memory transfers in, rather than having to be learned from
    // scratch. Guarded to the whiteboard sub-tab and away from anything with
    // its own idea of what typing means (an input, a textarea, a
    // contenteditable note), the same guard the app's other global shortcuts
    // already use.
    const WB_TOOL_KEYS = {
      // V selects and H is the hand, the way every whiteboard people already
      // know binds them. V used to be Pan (and S Select); S stays as an alias
      // so the old habit still works.
      v: "select",
      h: "pan",
      s: "select",
      k: "lasso",
      p: "draw",
      m: "highlighter",
      l: "line",
      a: "arrow",
      r: "rect",
      o: "circle",
      g: "triangle",
      d: "diamond",
      t: "text",
      e: "eraser",
      b: "bucket",
      x: "delete",
      // WHITEBOARD_PLAN.md decision 8 names N for the sticky and C for the
      // connector; both were tools with no key at all, which the Phase 1 sweep
      // measured ("18 tools, 3 without a key"). The board has *two* connectors
      // and the decision names one letter, so the second takes the shifted form
      // of the same letter (recorded in INBOX with its recommendation rather
      // than decided here; see `WB_TOOL_SHIFT_KEYS` below).
      n: "sticky",
      c: "link-straight",
      // tldraw's key for the same tool (decision 14). A selected map topic
      // keeps F for its focus: that handler runs first and returns.
      f: "frame",
    };
    // Shift + the same letter, for the second tool of a pair. One table rather
    // than an `if` beside the dispatch, so a third pair cannot be added in a
    // different shape.
    const WB_TOOL_SHIFT_KEYS = {
      c: "link-curved",
    };
    // Keys that press a button rather than pick a tool: uploading an image is an
    // action with a file dialog behind it, not a mode you hold. Declared on the
    // markup (`data-wb-key`) so the sweep reads the same source the tooltip does.
    const WB_ACTION_KEYS = {
      i: "wb-add-image",
    };
    // Held space = pan, from whatever tool you are holding. The flag is read by
    // `wbZoomFilter`; nothing about the active tool changes, so releasing space
    // puts you back exactly where you were rather than in a different mode.
    //
    // The cursor changes with it, because a modifier that alters what a drag
    // does has to say so before the drag, a grab cursor is how every canvas
    // app signals this, and without it "space does something" is a secret.
    const wbCanvasEl = () => wbInstances.container();
    function wbSetSpaceHeld(held) {
      if (wbSpaceHeld === held) return;
      wbSpaceHeld = held;
      const el = wbCanvasEl();
      if (el) el.classList.toggle("wb-space-pan", held);
    }
    document.addEventListener("keyup", (e) => {
      if (e.code === "Space") wbSetSpaceHeld(false);
    });
    return { WB_ACTION_KEYS, WB_TOOL_KEYS, WB_TOOL_SHIFT_KEYS, wbSetSpaceHeld };
  }

  function wbInitMenusPart4({ wbSetSpaceHeld }) {
    // A board left while space is down would otherwise stay stuck in pan.
    window.addEventListener("blur", () => wbSetSpaceHeld(false));

    // **Clicking the board gives the board the keyboard.** Single-key
    // shortcuts are guarded (correctly) against firing while a field has
    // focus, but a canvas is not focusable by default, so clicking it left
    // focus wherever it happened to be, on whatever control was touched last,
    // or on the lock screen's own password field for a freshly unlocked app.
    // A `tabindex` (index.html) plus this makes the board take focus the way
    // every other surface does, so the tool keys work after clicking the thing
    // they act on. It was out of the tab order while Tab on it did nothing; it
    // is a stop since INBOX 445, because Tab on it now walks the items
    // (`wbWalkItems`), which is the only way to a shape without a pointer.
    wbInstances.on("pointerdown", (e) => {
      // Any editable body, not the two class names that were editable when
      // this was written: pulling focus to the canvas out from under a map
      // node's editor is the other half of "I cant highlight text in mindmap
      // text boxes", the caret went to the container mid-gesture.
      if (e.target.closest(".whiteboard-floating-panel, [contenteditable=true]")) return;
      wbInstances.container()?.focus({ preventScroll: true });
      // A press on the map is the strongest way to say you are working in it.
      wbMapKeysArmed = true;
    });
    //: **Focus landing on any control outside the canvas disarms Tab.** The
    //: keyboard user walking the toolbar is not working in the map, and the Tab
    //: that carries focus off the last control lands on the page body, where an
    //: armed flag from an earlier click would add a topic (measured: sixty Tabs
    //: from the top bar added fifteen). The canvas, its topics and the editor
    //: inside a topic are not "outside", so a topic being typed into keeps it.
    document.addEventListener("focusin", (e) => {
      if (!wbInstances.container()?.contains(e.target)) wbMapKeysArmed = false;
    });

    //: On `window`, capturing, so it runs before the app zoom's own capture
    //: listener on `document` (settings-panes.js) and can stop it.
    window.addEventListener("keydown", wbZoomKey, true);
    return {};
  }

  //: The boards list shares the board's tab: with no canvas shown, no key is the board's (L-general-4751).
  function wbBoardShown() {
    return ["library-view-whiteboard", "wb-canvas-view"].every((id) => document.getElementById(id)?.classList.contains("hidden") === false);
  }

  function wbMenusKeydownPart1({ e, selectWbTool, wbSetSpaceHeld }) {
      if (typeof e.key !== "string") return null; // a keydown with no key (see the ring's handler above)
      //: A key typed inside an embed is for that board (L-whiteboard-54), and only
      //: when it may be edited; any other is the page board's, while it shows.
      const embed = wbInstances.embedFor(e.target);
      if (embed ? !embed.editable : !wbBoardShown()) return null;
      wbInstances.activate(embed || wbInstances.page);
      //: **Escape takes back a gesture in flight** before it does anything
      //: else (see `wbCancelGesture`): with a drag, a resize, a turn or a line
      //: half drawn, that is the only thing the key can mean, and the
      //: selection it would otherwise clear is the one being dragged.
      if (e.key === "Escape" && wbCancelGesture()) {
        e.preventDefault();
        e.stopImmediatePropagation();
        return null;
      }
      const tag = (document.activeElement?.tagName || "").toLowerCase();
      // Ctrl+F is deliberately *not* bound here. The app already owns it for
      // "Find on this page", and binding it a second time opened both bars at
      // once: `preventDefault` does not stop another listener, only the
      // browser. `openGlobalFind` in wiring.js now hands off to the board search
      // when a board is open, which is one owner for one shortcut and the same
      // shape as the handoff it already does for the lightbox's find.
      // `offsetParent` is the visibility half, and it is load-bearing: the lock
      // overlay's own password field keeps DOM focus after the overlay is
      // hidden, so on a freshly unlocked app `activeElement` is an `<input>`
      // that nobody can see or type into, and this guard then swallowed every
      // single-key shortcut on the board (V/H/P, `n`, `/`) for the whole
      // session. Measured, not guessed: `document.activeElement` read
      // `INPUT#lock-password` on a board that had been open for minutes. A
      // field you cannot see is not a field you are typing in.
      const active = document.activeElement;
      const typing = active
        && (tag === "input" || tag === "textarea" || active.isContentEditable)
        && active.offsetParent !== null;
      if (typing) return null;
      //: Ctrl+H is find and replace, as in draw.io and every editor; the
      //: browser's history window has no meaning inside the app.
      if ((e.ctrlKey || e.metaKey) && !e.altKey && !e.shiftKey && e.key.toLowerCase() === "h" && !wbIsMap()) {
        e.preventDefault();
        wbOpenBoardSearch({ replace: true });
        return null;
      }
      if (wbMapCatchTypeahead(e)) return null;
      // **Shift+N for the overview, because bare N is the sticky note**
      // (WHITEBOARD_PLAN.md decision 8). This took the bare letter first,
      // "matching the single-letter tool keys this board already uses", and the
      // plan then gave that letter to a tool, which is the collision the Phase 1
      // sweep found: N selected nothing and opened the overview instead. Same
      // letter shifted rather than a third letter invented, the same shape the
      // second connector takes on Shift+C. Modifier chords are still left alone
      // so Ctrl+N opens a browser window.
      // `e.shiftKey` plus the lower-cased letter, not `e.key === "N"`: a real
      // keyboard reports the shifted letter as "N", but not every source does
      // (Playwright's own `Shift+n` sends shiftKey with key "n"), and the rest
      // of this handler already reads letters the lower-cased way.
      if (e.shiftKey && e.key.toLowerCase() === "n" && !e.ctrlKey && !e.metaKey && !e.altKey) {
        e.preventDefault();
        wbToggleNavigator();
        return null;
      }
      //: "/" goes to the Library search (draw.io's sidebar search); Ctrl+F is the board's find.
      if (e.key === "/" && !e.ctrlKey && !e.metaKey && !e.altKey) {
        e.preventDefault();
        wbOpenSidebar("library");
        return null;
      }
      if (e.code === "Space") {
        //: **Space stays the pan, except on a fold control** (MINDMAP_PLAN.md
        //: §12.0). §12.1 item 7 asks for "reopens on click and on Space", and
        //: held space is this canvas's pan gesture from every tool
        //: (`wbZoomFilter`): a map node is selected nearly all the time once
        //: someone is editing, so binding Space to collapse would take the pan
        //: away exactly when it is most used, and would make a map pan
        //: differently from a board. So Space folds a branch where the plan
        //: asked it to, on the fold control itself: with the keyboard focus on
        //: a node's chevron or the dock's Collapse button, this handler stands
        //: aside and the browser's own button activation runs (the dock's own
        //: Collapse button left with §12.5; the ring's Fold slot took its place).
        //: `C` is the key
        //: for the same thing with the canvas focused (below).
        if (document.activeElement?.closest(".wb-map-collapse, #wb-radial-collapse")) return null;
        //: **Space presses a focused control** (L-whiteboard-87, WCAG 2.1.1): it was
        //: swallowed for Insert, Present, Format, Undo and every other button in the
        //: view. The pan is for the canvas and the body; a button, tab, switch or menu
        //: row keeps its own Space.
        if (document.activeElement?.closest("button, a[href], summary, [role='button'], [role='tab'], [role='switch'], [role='menuitem'], [role='menuitemcheckbox'], [role='menuitemradio'], [role='checkbox'], [role='option']")) return null;
        // preventDefault so the page does not scroll under the board.
        e.preventDefault();
        wbSetSpaceHeld(true);
        return null;
      }
      // Escape cascades one level at a time, the way every editor does it:
      // with something selected it clears the selection and leaves the tool
      // alone; with nothing selected it returns to Select. One key that did
      // both at once meant deselecting a shape mid-pen-session also threw
      // away the pen.
      if (e.key === "Escape") {
        // A selection drag in flight (or a rectangle a previous one left
        // behind) goes first, Escape is where people reach when something is
        // stuck on the canvas, and it did nothing about this before.
        //:
        //: **And when one was in flight, that is all it does** (the conventions
        //: pass, `wbmarqueeescape.js`). It went on to clear the selection too,
        //: so a Shift-drag meant to add to a selection, taken back with Escape,
        //: lost the selection it was adding to: one key, two things undone.
        //: The drag's own release then finds nothing to finish, so the rest of
        //: the pointer's travel selects nothing either.
        if (wbClearSelectionOverlays()) return null;
        if (wbSelectedItem || wbMultiSelection.size > 0) clearWbSelection();
        else selectWbTool("select");
        return null;
      }
      // --- a map's own keys (MINDMAP_PLAN.md §5 item 5) ----------------------
      //
      // Obsidian Canvas Mindmap's set, which is the de-facto standard, and the
      // reason this block sits *above* the card gestures and the arrow-key
      // nudge below rather than beside them: on a map, Delete means "this
      // subtree, undoably" and the arrows mean "walk the tree", both of which
      // the generic handlers further down would otherwise have already claimed.
      // Every branch returns, so nothing here falls through to them.
      //: Tab on a focused board canvas walks its items (`wbWalkItems`); off the
      //: end it is left to the browser, so focus moves on.
      if (
        e.key === "Tab" && !e.ctrlKey && !e.metaKey && !e.altKey && !wbIsMap()
        && document.activeElement?.id === "whiteboard-container"
      ) {
        if (wbWalkItems(e.shiftKey ? -1 : 1)) e.preventDefault();
        return null;
      }
      //: **A map with nothing selected takes its root on the first arrow, Enter or Home** (L-whiteboard-94): a reopened
      //: map had no way in from the keyboard (4 of 4 keys did nothing).
      if (
        wbIsMap() && !wbSelectedItem && wbMultiSelection.size === 0 && !e.ctrlKey && !e.metaKey && !e.altKey && !e.shiftKey
        && ["ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight", "Enter", "Home"].includes(e.key)
        && [document.body, $("whiteboard-container")].includes(document.activeElement)
      ) {
        const root = wbMapIndex().roots[0];
        if (root) {
          e.preventDefault();
          selectWbItem("object", root.id);
          $("whiteboard-container")?.focus({ preventScroll: true });
          return null;
        }
      }
      const mapNode = wbSelectedMapNode();
      return { mapNode };
  }

  //: Ctrl+Shift+arrows move the topic among its siblings (§12.0's keys; missing until INBOX 445). Up and Left are
  //: earlier, Down and Right later, so the keys read the same in a tree laid out across. True when it took the key.
  function wbMapSiblingKey(e, mapNode) {
    if (
      (e.ctrlKey || e.metaKey) && e.shiftKey && !e.altKey
      && ["ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight"].includes(e.key)
    ) {
      e.preventDefault();
      wbMapMoveAmongSiblings(mapNode.id, e.key === "ArrowUp" || e.key === "ArrowLeft" ? -1 : 1);
      return true;
    }
    return false;
  }

  //: **A printable key no map key claimed opens the topic with that key typed** (L-mindmap-2130: Enter, then "Child B"
  //: on a selected topic fell through to the tool letters, set pan and lost the text). It goes through the typeahead a
  //: new topic uses. The map's bare letters stay as documented: c folds, f focuses, m moves under; a capital (Shift+C
  //: included) is text, and the cross-link is the tool bar's, the topic menu's or the palette's. True when it took the key.
  function wbMapTypeKey(e, mapNode) {
    if (
      e.key.length === 1 && e.key !== " " && !e.ctrlKey && !e.metaKey && !e.altKey && !e.isComposing
      && mapNode.kind === "topic" && (e.shiftKey || !["c", "f", "m"].includes(e.key))
    ) {
      e.preventDefault();
      wbMapTypeahead = { text: e.key, at: performance.now() };
      wbMapEditNode(mapNode.id);
      return true;
    }
    return false;
  }

  //: Enter adds beside, Shift+Enter above, Ctrl+Enter a parent. True when the key is not for anything after the map's.
  //: **A control reached with the keyboard keeps its own Enter** (L-mindmap-8501): on a toolbar button it added a
  //: topic, so no menu of the strip could be opened without a pointer. After a click the key is the map's still.
  function wbMapEnterKey(e, mapNode) {
    const at = document.activeElement;
    if (!wbInstances.container()?.contains(at) && at?.matches("button:focus-visible, [role='menuitem']:focus-visible, a:focus-visible")) return true;
    const chord = e.ctrlKey || e.metaKey;
    if (e.altKey || (chord && e.shiftKey)) return false;
    e.preventDefault();
    if (chord) wbMapInsertParent(mapNode.id);
    else wbMapAddSibling(mapNode.id, { above: e.shiftKey });
    return true;
  }

  function wbMenusKeydownPart2({ e, mapNode, selectWbTool }) {
      if (mapNode) {
        //: Any real key (not a bare modifier) means the person is working in
        //: the map; arrows, Enter, F2 and the rest below all arm Tab.
        if (e.key !== "Tab" && !["Shift", "Control", "Alt", "Meta"].includes(e.key)) wbMapKeysArmed = true;
        if (e.key === "Tab") {
          //: **Not armed, or focus is on some other control: Tab is Tab.** With
          //: a topic selected it used to add a child from anywhere, so a
          //: keyboard user could not leave the map without Escape first, and the
          //: Tab that carried focus in added a topic nobody asked for
          //: (INBOX 445, second audit). Focus on the canvas (or on nothing)
          //: after a click or a map key still adds; Escape then Tab leaves.
          const at = document.activeElement;
          const onMap = !at || at === document.body || Boolean(wbInstances.container()?.contains(at));
          if (!wbMapKeysArmed || !onMap) return null;
          e.preventDefault();
          // Shift+Tab outdents. Through `/move`, which is the only endpoint
          // that runs the cycle check, see `wbMapOutdent`.
          if (e.shiftKey) wbMapOutdent(mapNode.id);
          else wbMapAddChild(mapNode.id);
          return null;
        }
        if (e.key === "Enter" && wbMapEnterKey(e, mapNode)) return null;
        if (wbMapSiblingKey(e, mapNode)) return null;
        if (e.key === "F2") {
          e.preventDefault();
          wbMapEditNode(mapNode.id);
          return null;
        }
        if (wbMapTypeKey(e, mapNode)) return null;
        //: C folds and unfolds the selected branch, the canvas-focused half of
        //: the Space decision above. A letter rather than a modifier chord
        //: because it sits beside the map's other bare keys (Tab, Enter, F,
        //: the arrows). `c` became the connector's key on a *board*
        //: (WHITEBOARD_PLAN decision 8, `WB_TOOL_KEYS`), and Connect is one of
        //: the three sections a map keeps. The two never collide because this
        //: branch runs only with a map node selected and returns: with a topic
        //: in hand C folds it, with nothing selected C reaches for the
        //: cross-link, which is the only thing C could usefully mean there.
        if ((e.key === "m" || e.key === "M") && !e.ctrlKey && !e.metaKey && !e.altKey && !e.shiftKey) {
          e.preventDefault();
          wbMapMoveUnder(mapNode.id);
          return null;
        }
        if ((e.key === "c" || e.key === "C") && !e.ctrlKey && !e.metaKey && !e.altKey) {
          e.preventDefault();
          //: **Shift+C connects instead** (§12.5, so that every slot in the ring
          //: is also a key). On a board Shift+C is the curved connector, so this
          //: is the same letter doing the same kind of thing with a topic in
          //: hand: pick the connector and say what to drag.
          if (e.shiftKey) {
            selectWbTool("link-straight");
            toast("Drag from this topic to the one it should join.");
            return null;
          }
          wbMapToggleCollapse(mapNode.id);
          return null;
        }
        //: The ring's "More" as a key: the platform's own menu key, and Shift+F10
        //: for the keyboards without one. Both are what a browser fires for a
        //: context menu, so this is the same gesture the pointer makes, from the
        //: keyboard, and it is why nothing in the node's menu is pointer-only.
        if (e.key === "ContextMenu" || (e.key === "F10" && e.shiftKey)) {
          e.preventDefault();
          const el = wbInstances.query(`.wb-object[data-id="${mapNode.id}"]`);
          const box = el?.getBoundingClientRect();
          wbCloseMapRadial();
          wbOpenMapNodeMenu(mapNode, box ? box.left + box.width / 2 : 0, box ? box.bottom + 4 : 0);
          return null;
        }
        //: F focuses here, and F again lets the whole map back (§5 item 18).
        //: One key for both directions because focus is a mode you look through
        //: rather than a thing you set: the way out has to be as cheap as the
        //: way in, or people stop using it.
        if ((e.key === "f" || e.key === "F") && !e.ctrlKey && !e.metaKey && !e.altKey) {
          e.preventDefault();
          if (wbMapFocusState && wbMapFocusState.id === mapNode.id) wbMapClearFocus();
          else wbMapSetFocus(mapNode.id);
          return null;
        }
        if ((e.key === "Delete" || e.key === "Backspace") && !e.ctrlKey && !e.metaKey) {
          e.preventDefault();
          wbMapDeleteSubtree(mapNode.id);
          return null;
        }
        // The arrows go from topic to topic, but only unmodified. Shift/Ctrl arrows stay
        // with the nudge below, so a node that genuinely needs moving by hand
        // still can be.
        if (
          ["ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight"].includes(e.key)
          && !e.shiftKey && !e.ctrlKey && !e.metaKey && !e.altKey
        ) {
          e.preventDefault();
          wbMapNavigate(mapNode.id, e.key);
          return null;
        }
      }

      // Delete/Backspace with a selection, the other half of Select as a
      // real tool: previously the only way to delete anything was switching
      // to the Delete tool and clicking it.
      // wbMultiSelection alongside wbSelectedItem: deleteWbSelection() already
      // handles a marquee multi-select correctly, but this guard only ever
      // checked the single-item variable - the two are mutually exclusive by
      // construction, so a multi-selection left this false and Delete/
      // Backspace silently did nothing. Reported directly.
      if ((e.key === "Delete" || e.key === "Backspace") && (wbSelectedItem || wbMultiSelection.size > 0)) {
        e.preventDefault();
        deleteWbSelection();
        return null;
      }
      return {};
  }

  function wbInitMenusPart5({ WB_ACTION_KEYS, WB_TOOL_KEYS, WB_TOOL_SHIFT_KEYS, selectWbTool, wbSetSpaceHeld }) {
    document.addEventListener("keydown", (e) => {
      if (typeof e.key !== "string") return;
      //: **A key something off the board has answered is spent** (L-mindmap-8501): Enter on a map's card in the Library
      //: opened the map at once when it was still loaded, and then, on its way up here, added a topic to it.
      if (e.defaultPrevented && !wbInstances.container()?.contains(e.target)) return;
      //: **A menu's own keys are not the board's** (tester, 2026-12-26): Right in the Branch line menu walked the map,
      //: which shut the menu, and arrows in any open menu nudged the selection under it. Chords (Undo) still pass.
      if (!e.ctrlKey && !e.metaKey && !e.altKey && /^(.|Arrow\w+|Home|End|Enter|Tab)$/.test(e.key) && e.target?.closest?.("[role=menu]")) return;
      const r1 = wbMenusKeydownPart1({ e, selectWbTool, wbSetSpaceHeld });
      if (!r1) return;
      const { mapNode } = r1;
      const r2 = wbMenusKeydownPart2({ e, mapNode, selectWbTool });
      if (!r2) return;
      const r3 = wbMenusKeys.part3({ e });
      if (!r3) return;
      const { editKey } = r3;
      const r4 = wbMenusKeys.part4({ WB_ACTION_KEYS, WB_TOOL_KEYS, WB_TOOL_SHIFT_KEYS, e, editKey, selectWbTool });
      if (!r4) return;
    });
    return {};
  }

  function wbInitMenus({ updateWbCursor, undoBtn, selectWbTool }) {
    const { boardMenus, closeAllWbMenus, panelSwitches, syncPanelSwitches } = wbInitMenusPart1();
    const { dockToggle, toolsPanel, viewHost } = wbInitMenusPart2({ boardMenus, closeAllWbMenus, panelSwitches, syncPanelSwitches });
    const { WB_ACTION_KEYS, WB_TOOL_KEYS, WB_TOOL_SHIFT_KEYS, wbSetSpaceHeld } = wbInitMenusPart3({ dockToggle, toolsPanel, undoBtn, updateWbCursor, viewHost });
    wbInitMenusPart4({ wbSetSpaceHeld });
    wbInitMenusPart5({ WB_ACTION_KEYS, WB_TOOL_KEYS, WB_TOOL_SHIFT_KEYS, selectWbTool, wbSetSpaceHeld });
  }

  //: Up, Down, Home and End walk the rows (a flyout's own rows walk themselves, menus.js); Tab closes; nothing pressed
  //: here reaches the board. Escape is the capture listener's, below.
  wbInitMenus.keys = wbCtxMenuKeys;
  function wbCtxMenuKeys(event) {
    const all = [...event.currentTarget.querySelectorAll(':scope > .menu-item, :scope > .menu-group > .menu-item, :scope > .menu-icon-row > .menu-item')];
    const shown = all.filter((row) => row.getClientRects().length);
    //: The icon row is one stop for Up and Down; Left and Right walk along it.
    const bar = document.activeElement?.closest(".menu-icon-row");
    const along = bar && { ArrowRight: 1, ArrowLeft: -1 }[event.key];
    if (along) {
      const icons = [...bar.children];
      icons[(icons.indexOf(document.activeElement) + along + icons.length) % icons.length].focus();
      event.preventDefault();
    }
    const stop = (row) => (row.parentElement === bar ? document.activeElement : row.parentElement.firstElementChild);
    const rows = shown.filter((row) => !row.parentElement.matches(".menu-icon-row") || row === stop(row));
    const at = rows.indexOf(document.activeElement);
    const to = { ArrowDown: (at + 1) % rows.length, ArrowUp: (at - 1 + rows.length) % rows.length, Home: 0, End: rows.length - 1 }[event.key];
    if (event.key === "Tab") wbCloseContextMenu();
    if (to !== undefined && at >= 0) {
      event.preventDefault();
      rows[to]?.focus();
    }
    if (event.key !== "Escape") event.stopPropagation();
  }

  //: The file's surface: what other files call (L634).
  Object.assign(window, { wbInitMenus });
})();
